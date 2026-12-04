# Práctica 2 · Ingesta, calibración y procesamiento de imágenes con ROS 2


## Documentación

- [Enunciado y tareas de la práctica](docs/TASKS.md)
- [Bitácora de desarrollo](docs/LOGS.md)
- [Documentación base del entorno Docker/ROS 2](docs/README-INITIAL.md)

## Paquete `procesador_imagen_camara`

```text
ros_workspace/src/procesador_imagen_camara/
├── procesador_imagen_camara/
│   ├── image_ingestor.py   # Nodo suscriptor: cv_bridge, filtro y guardado
│   ├── frame_filter.py     # Decide si una imagen es distinta (timestamp + píxeles)
│   └── image_storage.py    # Guarda el lote como image_01.png ... image_10.png
└── imagenes/               # Capturas generadas en ejecución (ignoradas en Git)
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
ros2 launch launcher_robots_lab_robotica launch_cam.launch.py cam_path:=/dev/video0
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

### Prueba sin cámara (macOS / Windows)

`image_tools` publica imágenes sintéticas en movimiento en `/image`:

```bash
ros2 run image_tools cam2image --ros-args -p burger_mode:=true
ros2 run procesador_imagen_camara image_ingestor --ros-args -p image_topic:=/image
```
