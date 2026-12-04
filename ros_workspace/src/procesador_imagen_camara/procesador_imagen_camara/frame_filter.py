"""Filtro que decide si una imagen es distinta de las ya aceptadas."""
import cv2
import numpy as np


class FrameDistinctnessFilter:
    """
    Comprobar que una imagen nueva es distinta de las ya aceptadas.

    Se aplican dos criterios complementarios:

    * Marca de tiempo: el driver puede reenviar el mismo buffer V4L2 con la
      misma cabecera, así que solo se admiten imágenes con un timestamp
      estrictamente posterior al de la última aceptada.
    * Contenido: dos frames con distinto timestamp pueden ser prácticamente
      idénticos si la escena está quieta. Se calcula la diferencia absoluta
      media por píxel frente a CADA imagen aceptada (no solo la última), de
      modo que las imágenes sean distintas entre sí dos a dos.
    """

    def __init__(self, min_mean_pixel_difference: float) -> None:
        """
        Inicializar el filtro.

        Args:
            min_mean_pixel_difference: Diferencia media mínima por píxel
                (escala 0-255) para considerar dos imágenes distintas.
                Debe superar el ruido del sensor con la escena quieta.
        """
        self._min_mean_pixel_difference: float = min_mean_pixel_difference
        self._last_accepted_stamp_ns: int | None = None

    def is_distinct(
        self,
        frame: np.ndarray,
        stamp_ns: int,
        accepted_frames: list[np.ndarray],
    ) -> bool:
        """
        Indicar si la imagen cumple los criterios de timestamp y contenido.

        Args:
            frame: Imagen candidata en formato OpenCV.
            stamp_ns: Marca de tiempo de la cabecera en nanosegundos.
            accepted_frames: Imágenes aceptadas previamente.

        Returns:
            True si la imagen es nueva en el tiempo y distinta de todas
            las aceptadas.
        """
        if not self._is_newer(stamp_ns):
            return False
        return all(
            self._mean_pixel_difference(frame, accepted)
            >= self._min_mean_pixel_difference
            for accepted in accepted_frames
        )

    def mark_accepted(self, stamp_ns: int) -> None:
        """
        Registrar el timestamp de la imagen que se acaba de aceptar.

        Args:
            stamp_ns: Marca de tiempo de la imagen aceptada en nanosegundos.
        """
        self._last_accepted_stamp_ns = stamp_ns

    def _is_newer(self, stamp_ns: int) -> bool:
        """
        Comprobar que el timestamp es posterior al de la última aceptada.

        Args:
            stamp_ns: Marca de tiempo candidata en nanosegundos.

        Returns:
            True si no hay ninguna aceptada aún o si el timestamp es mayor.
        """
        if self._last_accepted_stamp_ns is None:
            return True
        return stamp_ns > self._last_accepted_stamp_ns

    @staticmethod
    def _mean_pixel_difference(
        frame_a: np.ndarray,
        frame_b: np.ndarray,
    ) -> float:
        """
        Calcular la diferencia absoluta media por píxel entre dos imágenes.

        cv2.absdiff evita el desbordamiento que daría restar directamente
        dos arrays uint8 (por ejemplo, 10 - 20 daría 246 en lugar de 10).

        Args:
            frame_a: Primera imagen.
            frame_b: Segunda imagen, con el mismo tamaño y canales.

        Returns:
            Media de la diferencia absoluta en todos los píxeles y canales.
        """
        return float(np.mean(cv2.absdiff(frame_a, frame_b)))
