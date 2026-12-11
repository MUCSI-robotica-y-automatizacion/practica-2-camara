from glob import glob

from setuptools import find_packages, setup

package_name = 'procesador_imagen_camara'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', glob('launch/*.launch.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='hemgg3',
    maintainer_email='hemgg3@todo.todo',
    description='Ingesta y almacenamiento de imágenes de una cámara USB.',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'image_ingestor = procesador_imagen_camara.image_ingestor:main',
            'image_undistorter = procesador_imagen_camara.image_undistorter:main',
        ],
    },
)
