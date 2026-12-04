"""Nodo de ROS 2 que se suscribe a la cámara e ingiere sus imágenes."""
from pathlib import Path

from cv_bridge import CvBridge, CvBridgeError
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import Image

from procesador_imagen_camara.frame_filter import FrameDistinctnessFilter
from procesador_imagen_camara.image_storage import ImageStorage

NODE_NAME: str = 'image_ingestor'
IMAGE_TOPIC_PARAM: str = 'image_topic'
DEFAULT_IMAGE_TOPIC: str = '/image_raw'
OUTPUT_DIR_PARAM: str = 'output_dir'
# Carpeta dentro del código fuente montado como volumen en Docker, para que
# las imágenes se vean también desde el ordenador anfitrión. Está en el
# .gitignore para no subir capturas al repositorio.
DEFAULT_OUTPUT_DIR: str = '~/ros_workspace/src/procesador_imagen_camara/imagenes'
MIN_DIFFERENCE_PARAM: str = 'min_mean_pixel_difference'
# Con la escena quieta, el ruido del sensor de una webcam da diferencias
# medias de ~1 nivel de gris entre frames; 3.0 exige un cambio real.
DEFAULT_MIN_MEAN_PIXEL_DIFFERENCE: float = 3.0
TARGET_IMAGE_COUNT: int = 10
# usb_cam publica en RGB; OpenCV trabaja en BGR, así que pedimos a cv_bridge
# que haga la conversión de canales al recibir cada mensaje.
OPENCV_ENCODING: str = 'bgr8'
# Profundidad de la cola de la suscripción: si el procesado va más lento que
# la cámara se descartan los mensajes más antiguos en lugar de acumularlos.
SUBSCRIPTION_QUEUE_DEPTH: int = 10


class ImageIngestor(Node):
    """
    Suscriptor que ingiere imágenes distintas entre sí desde la cámara.

    Convierte cada mensaje Image a OpenCV exclusivamente con cv_bridge y
    solo acepta los frames que FrameDistinctnessFilter considera distintos.
    Al reunir TARGET_IMAGE_COUNT imágenes deja de escuchar, las guarda en
    disco con ImageStorage y marca el nodo como terminado.
    """

    def __init__(self) -> None:
        """Declarar parámetros, crear el filtro, cv_bridge y la suscripción."""
        super().__init__(NODE_NAME)
        self._bridge: CvBridge = CvBridge()
        self._accepted_frames: list[np.ndarray] = []
        self._is_finished: bool = False

        image_topic: str = self.declare_parameter(
            IMAGE_TOPIC_PARAM,
            DEFAULT_IMAGE_TOPIC,
        ).get_parameter_value().string_value
        output_dir: str = self.declare_parameter(
            OUTPUT_DIR_PARAM,
            DEFAULT_OUTPUT_DIR,
        ).get_parameter_value().string_value
        # expanduser resuelve '~' al home del usuario que ejecuta el nodo.
        self._storage: ImageStorage = ImageStorage(
            Path(output_dir).expanduser()
        )
        min_difference: float = self.declare_parameter(
            MIN_DIFFERENCE_PARAM,
            DEFAULT_MIN_MEAN_PIXEL_DIFFERENCE,
        ).get_parameter_value().double_value
        self._frame_filter: FrameDistinctnessFilter = (
            FrameDistinctnessFilter(min_difference)
        )

        self._image_subscription = self.create_subscription(
            Image,
            image_topic,
            self._image_callback,
            SUBSCRIPTION_QUEUE_DEPTH,
        )
        self.get_logger().info(
            f'Escuchando imágenes en {image_topic}. Esperando '
            f'{TARGET_IMAGE_COUNT} imágenes distintas '
            f'(diferencia media mínima: {min_difference}). '
            f'Se guardarán en {self._storage.output_dir}'
        )

    def is_finished(self) -> bool:
        """
        Indicar si el nodo ya ha terminado la ingesta y el guardado.

        Returns:
            True cuando las imágenes se han procesado y el nodo puede cerrarse.
        """
        return self._is_finished

    def _image_callback(self, msg: Image) -> None:
        """
        Convertir el mensaje recibido y aceptarlo si es una imagen distinta.

        Args:
            msg: Mensaje sensor_msgs/msg/Image publicado por usb_cam.
        """
        if self._is_ingestion_complete():
            return

        frame: np.ndarray | None = self._convert_to_opencv(msg)
        if frame is None:
            return

        stamp_ns: int = self._get_stamp_ns(msg)
        if not self._frame_filter.is_distinct(
            frame,
            stamp_ns,
            self._accepted_frames,
        ):
            return

        self._frame_filter.mark_accepted(stamp_ns)
        self._accepted_frames.append(frame)
        self.get_logger().info(
            f'Imagen distinta aceptada '
            f'{len(self._accepted_frames)}/{TARGET_IMAGE_COUNT}'
        )

        if self._is_ingestion_complete():
            self.get_logger().info(
                f'Ingesta completada: {TARGET_IMAGE_COUNT} imágenes distintas'
            )
            self._save_and_finish()

    def _get_stamp_ns(self, msg: Image) -> int:
        """
        Obtener la marca de tiempo del mensaje en nanosegundos.

        Algunos publicadores dejan la cabecera a cero; en ese caso se usa la
        hora de recepción para que el filtro por timestamp siga funcionando.

        Args:
            msg: Mensaje de imagen recibido.

        Returns:
            Marca de tiempo en nanosegundos.
        """
        stamp_ns: int = Time.from_msg(msg.header.stamp).nanoseconds
        if stamp_ns > 0:
            return stamp_ns
        return self.get_clock().now().nanoseconds

    def _save_and_finish(self) -> None:
        """Dejar de escuchar la cámara, guardar el lote y marcar el final."""
        # Se destruye la suscripción para no seguir recibiendo (y convirtiendo)
        # imágenes de la cámara que ya no se van a usar.
        self.destroy_subscription(self._image_subscription)
        try:
            saved_paths: list[Path] = self._storage.save_batch(
                self._accepted_frames
            )
            self.get_logger().info(
                f'{len(saved_paths)} imágenes guardadas en '
                f'{self._storage.output_dir}'
            )
        except OSError as error:
            self.get_logger().error(f'Error al guardar las imágenes: {error}')
        finally:
            self._is_finished = True

    def _is_ingestion_complete(self) -> bool:
        """
        Indicar si ya se han reunido todas las imágenes objetivo.

        Returns:
            True cuando se han aceptado TARGET_IMAGE_COUNT imágenes.
        """
        return len(self._accepted_frames) >= TARGET_IMAGE_COUNT

    def _convert_to_opencv(self, msg: Image) -> np.ndarray | None:
        """
        Convertir un mensaje Image de ROS 2 a un array de OpenCV.

        Args:
            msg: Mensaje de imagen a convertir.

        Returns:
            Imagen BGR como array de NumPy, o None si la conversión falla
            (por ejemplo, con un encoding no soportado).
        """
        try:
            return self._bridge.imgmsg_to_cv2(
                msg,
                desired_encoding=OPENCV_ENCODING,
            )
        except CvBridgeError as error:
            self.get_logger().error(f'Error al convertir la imagen: {error}')
            return None


def main(args: list[str] | None = None) -> None:
    """Arrancar rclpy, ejecutar el nodo hasta que termine y cerrarlo."""
    rclpy.init(args=args)
    node: ImageIngestor = ImageIngestor()
    try:
        # spin_once en bucle en lugar de spin() para poder salir solos en
        # cuanto el nodo termina, sin necesidad de pulsar Ctrl+C.
        while rclpy.ok() and not node.is_finished():
            rclpy.spin_once(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
