"""Nodo de ROS 2 que se suscribe a la cámara e ingiere sus imágenes."""
from cv_bridge import CvBridge, CvBridgeError
import numpy as np
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image

NODE_NAME: str = 'image_ingestor'
IMAGE_TOPIC_PARAM: str = 'image_topic'
DEFAULT_IMAGE_TOPIC: str = '/image_raw'
# usb_cam publica en RGB; OpenCV trabaja en BGR, así que pedimos a cv_bridge
# que haga la conversión de canales al recibir cada mensaje.
OPENCV_ENCODING: str = 'bgr8'
# Profundidad de la cola de la suscripción: si el procesado va más lento que
# la cámara se descartan los mensajes más antiguos en lugar de acumularlos.
SUBSCRIPTION_QUEUE_DEPTH: int = 10


class ImageIngestor(Node):
    """
    Suscriptor que recibe mensajes Image y los convierte a imágenes OpenCV.

    La conversión se hace exclusivamente con cv_bridge, tal y como exige
    el enunciado de la práctica.
    """

    def __init__(self) -> None:
        """Declarar parámetros, crear el puente cv_bridge y la suscripción."""
        super().__init__(NODE_NAME)
        self._bridge: CvBridge = CvBridge()

        image_topic: str = self.declare_parameter(
            IMAGE_TOPIC_PARAM,
            DEFAULT_IMAGE_TOPIC,
        ).get_parameter_value().string_value

        self._image_subscription = self.create_subscription(
            Image,
            image_topic,
            self._image_callback,
            SUBSCRIPTION_QUEUE_DEPTH,
        )
        self.get_logger().info(f'Escuchando imágenes en {image_topic}')

    def _image_callback(self, msg: Image) -> None:
        """
        Recibir un mensaje de la cámara y convertirlo a imagen OpenCV.

        Args:
            msg: Mensaje sensor_msgs/msg/Image publicado por usb_cam.
        """
        frame: np.ndarray | None = self._convert_to_opencv(msg)
        if frame is None:
            return

        height, width = frame.shape[:2]
        self.get_logger().info(
            f'Imagen recibida: {width}x{height} '
            f'(encoding original: {msg.encoding})'
        )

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
