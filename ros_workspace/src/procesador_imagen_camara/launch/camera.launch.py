"""Lanzador del publicador de imágenes de la cámara USB y de su visor."""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

VIDEO_DEVICE_ARG: str = 'video_device'
DEFAULT_VIDEO_DEVICE: str = '/dev/video0'
IMAGE_TOPIC: str = 'image_raw'
# La calibración guardada en config/ solo es válida para esta resolución.
IMAGE_WIDTH: int = 640
IMAGE_HEIGHT: int = 480
PIXEL_FORMAT: str = 'yuyv'
# Con -1, usb_cam respeta el brillo de la cámara. Su valor por defecto (50)
# quema la imagen en las webcams cuyo rango va de -64 a 64.
KEEP_CAMERA_BRIGHTNESS: int = -1


def generate_launch_description() -> LaunchDescription:
    """
    Declara el publicador de la cámara y el visor que muestra sus imágenes.

    Returns:
        Descripción con el dispositivo de vídeo como argumento de lanzamiento.
    """
    video_device_argument = DeclareLaunchArgument(
        VIDEO_DEVICE_ARG,
        default_value=DEFAULT_VIDEO_DEVICE,
        description='Dispositivo de la cámara, por ejemplo /dev/video0',
    )
    image_publisher = Node(
        package='usb_cam',
        executable='usb_cam_node_exe',
        name='usb_cam',
        output='screen',
        parameters=[{
            'video_device': LaunchConfiguration(VIDEO_DEVICE_ARG),
            'image_width': IMAGE_WIDTH,
            'image_height': IMAGE_HEIGHT,
            'pixel_format': PIXEL_FORMAT,
            'brightness': KEEP_CAMERA_BRIGHTNESS,
        }],
    )
    image_viewer = Node(
        package='rqt_image_view',
        executable='rqt_image_view',
        name='image_viewer',
        output='screen',
        arguments=[IMAGE_TOPIC],
    )
    return LaunchDescription([
        video_device_argument,
        image_publisher,
        image_viewer,
    ])
