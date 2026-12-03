"""Nodo de ROS 2 que se suscribe a la cámara e ingiere sus imágenes."""
from cv_bridge import CvBridge, CvBridgeError
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import Image

from procesador_imagen_camara.frame_filter import FrameDistinctnessFilter

NODE_NAME: str = 'image_ingestor'
IMAGE_TOPIC_PARAM: str = 'image_topic'
DEFAULT_IMAGE_TOPIC: str = '/image_raw'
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
    solo acepta los frames que FrameDistinctnessFilter considera distintos,
    hasta reunir TARGET_IMAGE_COUNT imágenes.
    """

    def __init__(self) -> None:
        """Declarar parámetros, crear el filtro, cv_bridge y la suscripción."""
        super().__init__(NODE_NAME)
        self._bridge: CvBridge = CvBridge()
        self._accepted_frames: list[np.ndarray] = []

        image_topic: str = self.declare_parameter(
            IMAGE_TOPIC_PARAM,
            DEFAULT_IMAGE_TOPIC,
        ).get_parameter_value().string_value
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
            f'(diferencia media mínima: {min_difference})'
        )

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

        stamp_ns: int = Time.from_msg(msg.header.stamp).nanoseconds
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
    """Arrancar rclpy, ejecutar el nodo y cerrarlo de forma ordenada."""
    rclpy.init(args=args)
    node: ImageIngestor = ImageIngestor()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
