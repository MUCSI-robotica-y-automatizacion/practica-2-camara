# Práctica 2 · Ingesta, calibración y procesamiento de imágenes con ROS 2


## Documentación

- [Enunciado y tareas de la práctica](docs/TASKS.md)
- [Bitácora de desarrollo](docs/LOGS.md)
- [Documentación base del entorno Docker/ROS 2](docs/README-INITIAL.md)

## Paquete `procesador_imagen_camara`

```text
ros_workspace/src/procesador_imagen_camara/
├── config/
│   └── camera_calibration.yaml  # Resultado de cameracalibrator
├── launch/
│   └── camera.launch.py         # Paso 1: publicador (usb_cam) y visor
├── procesador_imagen_camara/
│   ├── image_ingestor.py        # Paso 2: nodo suscriptor, filtro y guardado
│   ├── frame_filter.py          # Decide si una imagen es distinta (timestamp + píxeles)
│   ├── image_storage.py         # Guarda las imágenes como PNG
│   ├── calibration_loader.py    # Paso 4: lee el archivo de calibración
│   └── image_undistorter.py     # Paso 4: nodo que corrige la distorsión
└── imagenes/                    # Capturas generadas en ejecución (ignoradas en Git)
```

## Ejecución

> La cámara USB solo es accesible desde Docker en Linux. En macOS y Windows
> se puede compilar y probar con el publicador simulado (ver más abajo).

### 1. Iniciar el entorno y compilar

```bash
./lab.sh iniciar --lab        # Linux con cámara
./lab.sh terminal
cd ~/ros_workspace && colcon build --packages-select procesador_imagen_camara
source install/setup.bash
```

> **Importante:** `colcon build` copia el código de `src/` a `install/`, y
> `ros2 run` ejecuta esa copia. Tras **cada cambio** en el código hay que
> volver a compilar; si no, se ejecuta la versión anterior. Además, en cada
> terminal nueva del contenedor hay que repetir `source install/setup.bash`.

### 2. Paso 1: publicador de imágenes con `usb_cam`

```bash
ros2 launch procesador_imagen_camara camera.launch.py video_device:=/dev/video0
```

Publica en `/image_raw` y abre `rqt_image_view` para ver la cámara.

### 3. Paso 2: ingesta de 10 imágenes distintas

En otra terminal:

```bash
ros2 run procesador_imagen_camara image_ingestor
```

El nodo acepta solo imágenes con un timestamp posterior y una diferencia
media por píxel suficiente respecto a **todas** las ya aceptadas. Al reunir
10, las guarda en `ros_workspace/src/procesador_imagen_camara/imagenes/` y
termina solo. Mueve la cámara o la escena durante la captura.

Parámetros disponibles:

| Parámetro                   | Por defecto                                             | Descripción                                   |
|-----------------------------|---------------------------------------------------------|-----------------------------------------------|
| `image_topic`               | `/image_raw`                                            | Tópico de la cámara                           |
| `min_mean_pixel_difference` | `3.0`                                                   | Diferencia media mínima (0-255) entre imágenes |
| `output_dir`                | `~/ros_workspace/src/procesador_imagen_camara/imagenes` | Carpeta de salida                             |

Ejemplo:

```bash
ros2 run procesador_imagen_camara image_ingestor --ros-args -p min_mean_pixel_difference:=1.5
```

### 4. Paso 3: calibrar la cámara con `camera_calibration`

Con la cámara del paso 1 en marcha, en otra terminal:

```bash
ros2 run camera_calibration cameracalibrator --size 8x6 --square 0.025 \
    --no-service-check --ros-args -r image:=/image_raw
```

- `--size`: esquinas **interiores** del tablero (casillas menos una por lado).
- `--square`: lado de una casilla, en metros.

Hay que mover el tablero (o la cámara) hacia los lados, arriba, abajo, cerca,
lejos e inclinado hasta que las barras de la ventana se pongan verdes. Después,
**CALIBRATE** (tarda un poco) y **SAVE**. La hoja debe estar plana: curvada, la
calibración empeora.

SAVE deja el resultado en `/tmp/calibrationdata.tar.gz`. Para llevar el archivo
al paquete:

```bash
mkdir -p ~/ros_workspace/src/procesador_imagen_camara/config
tar -xzf /tmp/calibrationdata.tar.gz -C /tmp ost.yaml
cp /tmp/ost.yaml ~/ros_workspace/src/procesador_imagen_camara/config/camera_calibration.yaml
```

Cada cámara y resolución necesita su propia calibración. La versionada en el
repositorio es la de la webcam oficial de la práctica, a 640x480. Si se usa
otra cámara, hay que repetir este paso y sustituir el archivo.

### 5. Paso 4: aplicar la calibración

Con la cámara en marcha, en otra terminal:

```bash
ros2 run procesador_imagen_camara image_undistorter
```

El nodo convierte cada imagen con `cv_bridge`, la corrige con `cv2.undistort` y
la publica en `/image_undistorted`. Guarda además `calibracion_antes.png` y
`calibracion_despues.png` en `imagenes/`. Para ver el resultado en directo:

```bash
ros2 run rqt_image_view rqt_image_view /image_undistorted
```

Una comprobación sencilla es poner una regla delante de la cámara: en la imagen
corregida su borde debe verse recto.

| Parámetro           | Por defecto                       | Descripción                                          |
|---------------------|-----------------------------------|------------------------------------------------------|
| `image_topic`       | `/image_raw`                      | Tópico de la cámara                                  |
| `undistorted_topic` | `/image_undistorted`              | Tópico de la imagen corregida                        |
| `calibration_file`  | `config/camera_calibration.yaml`¹ | Archivo generado por `cameracalibrator`              |
| `output_dir`        | `imagenes/`¹                      | Carpeta de las imágenes de antes y después           |
| `alpha`             | `0.0`                             | `0.0` sin zonas negras; `1.0` sin perder píxeles     |
| `snapshot_frame`    | `30`                              | Número de imagen que se guarda como ejemplo          |

¹ Dentro de `~/ros_workspace/src/procesador_imagen_camara/`.

### Prueba sin cámara (macOS / Windows)

`image_tools` publica imágenes sintéticas en movimiento en `/image`. Se fija la
resolución a 640x480 porque es la de la calibración: con la que usa por defecto
(320x240), `image_undistorter` avisa y no corrige.

```bash
ros2 run image_tools cam2image --ros-args -p burger_mode:=true -p width:=640 -p height:=480
ros2 run procesador_imagen_camara image_ingestor --ros-args -p image_topic:=/image
ros2 run procesador_imagen_camara image_undistorter --ros-args -p image_topic:=/image
```
