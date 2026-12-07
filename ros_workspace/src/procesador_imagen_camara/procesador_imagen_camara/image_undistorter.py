"""Nodo de ROS 2 que corrige la distorsión de las imágenes de la cámara."""
from pathlib import Path

import cv2
from cv_bridge import CvBridge, CvBridgeError
import numpy as np
from procesador_imagen_camara.calibration_loader import (
    CameraCalibration,
    load_calibration,
)
from procesador_imagen_camara.image_storage import ImageStorage
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Image

NODE_NAME: str = 'image_undistorter'
IMAGE_TOPIC_PARAM: str = 'image_topic'
DEFAULT_IMAGE_TOPIC: str = '/image_raw'
UNDISTORTED_TOPIC_PARAM: str = 'undistorted_topic'
DEFAULT_UNDISTORTED_TOPIC: str = '/image_undistorted'
CALIBRATION_FILE_PARAM: str = 'calibration_file'
# Se lee del código fuente (montado como volumen) y no de install/, para que
# una calibración nueva se aplique sin tener que volver a compilar.
DEFAULT_CALIBRATION_FILE: str = (
    '~/ros_workspace/src/procesador_imagen_camara/config/'
    'camera_calibration.yaml'
)
OUTPUT_DIR_PARAM: str = 'output_dir'
DEFAULT_OUTPUT_DIR: str = '~/ros_workspace/src/procesador_imagen_camara/imagenes'
ALPHA_PARAM: str = 'alpha'
# 0.0 recorta hasta dejar solo píxeles válidos; 1.0 conserva todos los píxeles
# originales y deja zonas negras en los bordes.
DEFAULT_ALPHA: float = 0.0
SNAPSHOT_FRAME_PARAM: str = 'snapshot_frame'
# Número de imagen que se guarda como ejemplo de antes y después. Las primeras
# pueden salir oscuras mientras la cámara ajusta la exposición.
DEFAULT_SNAPSHOT_FRAME: int = 30
BEFORE_FILE_NAME: str = 'calibracion_antes.png'
AFTER_FILE_NAME: str = 'calibracion_despues.png'
OPENCV_ENCODING: str = 'bgr8'
QUEUE_DEPTH: int = 10


class ImageUndistorter(Node):
    """
    Aplicar la calibración a cada imagen de la cámara y publicar el resultado.

    Convierte el mensaje Image a OpenCV con cv_bridge, corrige la distorsión
    con cv2.undistort y publica la imagen corregida. Además guarda en disco
    una pareja de imágenes (antes y después) para poder compararlas.
    """

    def __init__(self) -> None:
        """Declarar parámetros, cargar la calibración y conectar los topics."""
        super().__init__(NODE_NAME)
        image_topic: str = self.declare_parameter(
            IMAGE_TOPIC_PARAM,
            DEFAULT_IMAGE_TOPIC,
        ).get_parameter_value().string_value
        undistorted_topic: str = self.declare_parameter(
            UNDISTORTED_TOPIC_PARAM,
            DEFAULT_UNDISTORTED_TOPIC,
        ).get_parameter_value().string_value
        calibration_file: str = self.declare_parameter(
            CALIBRATION_FILE_PARAM,
            DEFAULT_CALIBRATION_FILE,
        ).get_parameter_value().string_value
        output_dir: str = self.declare_parameter(
            OUTPUT_DIR_PARAM,
            DEFAULT_OUTPUT_DIR,
        ).get_parameter_value().string_value
        alpha: float = self.declare_parameter(
            ALPHA_PARAM,
            DEFAULT_ALPHA,
        ).get_parameter_value().double_value
        self._snapshot_frame: int = self.declare_parameter(
            SNAPSHOT_FRAME_PARAM,
            DEFAULT_SNAPSHOT_FRAME,
        ).get_parameter_value().integer_value

        self._bridge: CvBridge = CvBridge()
        self._storage: ImageStorage = ImageStorage(
            Path(output_dir).expanduser()
        )
        self._calibration: CameraCalibration = load_calibration(
            Path(calibration_file).expanduser()
        )
        # La matriz nueva depende solo de la calibración y de alpha, así que
        # se calcula una vez y no en cada imagen.
        self._new_camera_matrix: np.ndarray = self._compute_new_camera_matrix(
            alpha
        )
        self._received_frames: int = 0

        self._publisher = self.create_publisher(
            Image,
            undistorted_topic,
            QUEUE_DEPTH,
        )
        self._subscription = self.create_subscription(
            Image,
            image_topic,
            self._image_callback,
            QUEUE_DEPTH,
        )
        self.get_logger().info(
            f'Calibración cargada de {calibration_file}. Corrigiendo '
            f'{image_topic} y publicando en {undistorted_topic} '
            f'(alpha: {alpha})'
        )

    def _compute_new_camera_matrix(self, alpha: float) -> np.ndarray:
        """
        Calcular la matriz de cámara que tendrá la imagen ya corregida.

        Args:
            alpha: Entre 0.0 (sin zonas negras) y 1.0 (sin perder píxeles).

        Returns:
            Matriz 3x3 para la imagen corregida, del mismo tamaño que la
            original.
        """
        image_size: tuple[int, int] = (
            self._calibration.image_width,
            self._calibration.image_height,
        )
        new_camera_matrix, _ = cv2.getOptimalNewCameraMatrix(
            self._calibration.camera_matrix,
            self._calibration.distortion_coefficients,
            image_size,
            alpha,
        )
        return new_camera_matrix

    def _image_callback(self, msg: Image) -> None:
        """
        Corregir la imagen recibida, publicarla y guardar el ejemplo.

        Args:
            msg: Mensaje sensor_msgs/msg/Image publicado por usb_cam.
        """
        try:
            frame: np.ndarray = self._bridge.imgmsg_to_cv2(
                msg,
                desired_encoding=OPENCV_ENCODING,
            )
        except CvBridgeError as error:
            self.get_logger().error(f'Error al convertir la imagen: {error}')
            return

        if not self._matches_calibration(frame):
            return

        undistorted: np.ndarray = cv2.undistort(
            frame,
            self._calibration.camera_matrix,
            self._calibration.distortion_coefficients,
            None,
            self._new_camera_matrix,
        )
        self._publish(undistorted, msg)

        self._received_frames += 1
        if self._received_frames == self._snapshot_frame:
            self._save_comparison(frame, undistorted)

    def _matches_calibration(self, frame: np.ndarray) -> bool:
        """
        Comprobar que la imagen tiene la resolución de la calibración.

        La matriz de cámara está expresada en píxeles: aplicarla a otra
        resolución daría una corrección errónea sin ningún aviso.

        Args:
            frame: Imagen recibida en formato OpenCV.

        Returns:
            True si el ancho y el alto coinciden con los de la calibración.
        """
        height, width = frame.shape[:2]
        expected = (
            self._calibration.image_width,
            self._calibration.image_height,
        )
        if (width, height) == expected:
            return True
        self.get_logger().error(
            f'La imagen es de {width}x{height} y la calibración de '
            f'{expected[0]}x{expected[1]}: no se corrige',
            once=True,
        )
        return False

    def _publish(self, undistorted: np.ndarray, source: Image) -> None:
        """
        Publicar la imagen corregida con la cabecera de la original.

        Args:
            undistorted: Imagen corregida en formato OpenCV.
            source: Mensaje del que procede, para conservar su marca de tiempo.
        """
        message: Image = self._bridge.cv2_to_imgmsg(
            undistorted,
            encoding=OPENCV_ENCODING,
        )
        message.header = source.header
        self._publisher.publish(message)

    def _save_comparison(
        self,
        before: np.ndarray,
        after: np.ndarray,
    ) -> None:
        """
        Guardar la imagen original y la corregida para compararlas.

        Args:
            before: Imagen tal como la entrega la cámara.
            after: La misma imagen con la calibración aplicada.
        """
        try:
            self._storage.save_image(BEFORE_FILE_NAME, before)
            self._storage.save_image(AFTER_FILE_NAME, after)
        except OSError as error:
            self.get_logger().error(f'Error al guardar las imágenes: {error}')
            return
        self.get_logger().info(
            f'Guardadas {BEFORE_FILE_NAME} y {AFTER_FILE_NAME} en '
            f'{self._storage.output_dir}'
        )


def main(args: list[str] | None = None) -> None:
    """Arrancar rclpy y ejecutar el nodo hasta que se interrumpa."""
    rclpy.init(args=args)
    node: ImageUndistorter = ImageUndistorter()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
