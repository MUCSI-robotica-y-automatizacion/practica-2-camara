"""Lectura del archivo de calibración que genera camera_calibration."""
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import yaml

CAMERA_MATRIX_SHAPE: tuple[int, int] = (3, 3)


@dataclass(frozen=True)
class CameraCalibration:
    """
    Calibración de una cámara, válida solo para la resolución con que se hizo.

    Attributes:
        image_width: Ancho en píxeles de las imágenes calibradas.
        image_height: Alto en píxeles de las imágenes calibradas.
        camera_matrix: Matriz 3x3 con las distancias focales y el centro.
        distortion_coefficients: Cuánto curva la lente las líneas rectas.
    """

    image_width: int
    image_height: int
    camera_matrix: np.ndarray
    distortion_coefficients: np.ndarray


def load_calibration(path: Path) -> CameraCalibration:
    """
    Leer la matriz de cámara y la distorsión del YAML de cameracalibrator.

    Del archivo solo se usa lo que necesita cv2.undistort; las matrices de
    rectificación y proyección sirven para cámaras estéreo y para image_proc.

    Args:
        path: Ruta al archivo ost.yaml guardado por el calibrador.

    Returns:
        Calibración lista para usar con OpenCV.

    Raises:
        OSError: Si el archivo no existe o no se puede leer.
        KeyError: Si falta alguno de los campos esperados.
        ValueError: Si la matriz de cámara no tiene el tamaño correcto.
    """
    content = yaml.safe_load(path.read_text(encoding='utf-8'))
    camera_matrix: np.ndarray = np.array(
        content['camera_matrix']['data'],
        dtype=np.float64,
    ).reshape(CAMERA_MATRIX_SHAPE)
    distortion_coefficients: np.ndarray = np.array(
        content['distortion_coefficients']['data'],
        dtype=np.float64,
    )
    return CameraCalibration(
        image_width=int(content['image_width']),
        image_height=int(content['image_height']),
        camera_matrix=camera_matrix,
        distortion_coefficients=distortion_coefficients,
    )
