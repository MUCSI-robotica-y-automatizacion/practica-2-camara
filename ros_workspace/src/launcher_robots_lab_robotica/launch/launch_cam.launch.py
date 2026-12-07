from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    cam_path = LaunchConfiguration("cam_path")

    camara = Node(
        package="usb_cam",
        executable="usb_cam_node_exe",
        name="usb_cam",
        output="screen",
        parameters=[
            {
                "video_device": cam_path,
                "image_width": 640,
                "image_height": 480,
                "pixel_format": "yuyv",
                "camera_frame_id": "usb_cam",
                "io_method": "mmap",
                # -1: no tocar el brillo. Por defecto usb_cam lo pone en 50, que quema la imagen
                # en cámaras con otro rango.
                "brightness": -1,
            }
        ],
    )

    # El topic es relativo: /image_raw, o /cam1/image_raw con el espacio de nombres cam1
    visor = Node(
        package="rqt_image_view",
        executable="rqt_image_view",
        name="visor_imagen",
        output="screen",
        arguments=["image_raw"],
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument("cam_path", description="Dispositivo de la cámara, por ejemplo /dev/video0"),
            camara,
            visor,
        ]
    )
