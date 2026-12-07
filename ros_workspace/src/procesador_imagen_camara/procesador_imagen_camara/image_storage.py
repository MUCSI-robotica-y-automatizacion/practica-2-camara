"""Almacenamiento en disco de las imágenes ingeridas."""
from pathlib import Path

import cv2
import numpy as np

IMAGE_EXTENSION: str = '.png'
IMAGE_NAME_PREFIX: str = 'image_'
# Ceros a la izquierda en el índice para que los ficheros se ordenen bien
# alfabéticamente (image_02 antes que image_10).
INDEX_DIGITS: int = 2


class ImageStorage:
    """Guardar lotes de imágenes OpenCV como ficheros PNG numerados."""

    def __init__(self, output_dir: Path) -> None:
        """
        Inicializar el almacenamiento.

        Args:
            output_dir: Carpeta de destino; se crea si no existe.
        """
        self._output_dir: Path = output_dir

    @property
    def output_dir(self) -> Path:
        """Carpeta donde se escriben las imágenes."""
        return self._output_dir

    def save_batch(self, frames: list[np.ndarray]) -> list[Path]:
        """
        Guardar las imágenes como image_01.png, image_02.png, etc.

        Si ya existen ficheros con esos nombres de una ejecución anterior,
        se sobrescriben para que la carpeta refleje siempre la última ingesta.

        Args:
            frames: Imágenes BGR a guardar, en orden de captura.

        Returns:
            Rutas de los ficheros escritos, en el mismo orden.

        Raises:
            OSError: Si la carpeta no se puede crear o OpenCV no consigue
                escribir alguna imagen.
        """
        saved_paths: list[Path] = []
        for index, frame in enumerate(frames, start=1):
            image_path: Path = self._build_image_path(index)
            self._write_image(image_path, frame)
            saved_paths.append(image_path)
        return saved_paths

    def save_image(self, file_name: str, frame: np.ndarray) -> Path:
        """
        Guardar una imagen suelta con el nombre indicado.

        Args:
            file_name: Nombre del fichero, con su extensión.
            frame: Imagen BGR a guardar.

        Returns:
            Ruta del fichero escrito.

        Raises:
            OSError: Si la carpeta no se puede crear o OpenCV no consigue
                escribir la imagen.
        """
        image_path: Path = self._output_dir / file_name
        self._write_image(image_path, frame)
        return image_path

    def _write_image(self, image_path: Path, frame: np.ndarray) -> None:
        """
        Escribir una imagen en disco creando la carpeta si hace falta.

        Args:
            image_path: Ruta completa del fichero de destino.
            frame: Imagen BGR a guardar.

        Raises:
            OSError: Si la carpeta no se puede crear o OpenCV no consigue
                escribir la imagen.
        """
        self._output_dir.mkdir(parents=True, exist_ok=True)
        # cv2.imwrite no lanza excepción si falla: solo devuelve False.
        if not cv2.imwrite(str(image_path), frame):
            raise OSError(f'No se pudo escribir la imagen {image_path}')

    def _build_image_path(self, index: int) -> Path:
        """
        Construir la ruta del fichero para el índice dado.

        Args:
            index: Posición de la imagen en el lote, empezando en 1.

        Returns:
            Ruta completa del fichero PNG.
        """
        file_name: str = (
            f'{IMAGE_NAME_PREFIX}{index:0{INDEX_DIGITS}d}{IMAGE_EXTENSION}'
        )
        return self._output_dir / file_name
