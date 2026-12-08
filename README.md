# ChouiUI GIF Converter

[![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Android](https://img.shields.io/badge/Android-App-3DDC84?logo=android&logoColor=white)](android/)
[![Minecraft Bedrock](https://img.shields.io/badge/Minecraft-Bedrock-62B47A?logo=minecraft&logoColor=white)](https://www.minecraft.net/)
[![License](https://img.shields.io/badge/License-Private-lightgrey)](#)

Convierte cualquier GIF en un paquete de recursos animado `.mcpack` para **Minecraft Bedrock**.

El GIF aparece dentro del inventario del jugador y funciona en los modos **Survival** y **Creative**.

## Vista previa

### Aplicación de escritorio

![ChouiUI GIF Converter en Windows](docs/screenshots/windows-app-aalya.png)

### Vista previa del inventario animado

![Vista previa del inventario animado](docs/media/android-preview-aalya.gif)

## Características

- Convierte GIFs en paquetes `.mcpack`.
- Mantiene todos los frames de GIFs largos.
- Incluye vista previa de la animación.
- Conserva la velocidad original del GIF tanto como permite Minecraft Bedrock.
- Incluye inventario animado para Survival y Creative.
- Permite cambiar entre el inventario animado y el inventario creativo completo con el botón hamburguesa.
- Disponible para Windows y Android.

## Cómo usarlo en Windows

Necesitas **Python 3.8 o superior**.

```bash
pip install -r requirements.txt
python main.py
```

Después:

1. Selecciona un archivo `.gif`.
2. Pulsa el botón de conversión.
3. El programa generará un archivo `.mcpack`.
4. Importa el paquete en Minecraft Bedrock.

También puedes arrastrar un GIF directamente sobre la ventana de la aplicación.

## Compilar la aplicación Android

El proyecto Android está en la carpeta `android/`.

```bash
cd android
./gradlew assembleRelease
```

La aplicación Android usa la misma plantilla visual y genera paquetes `.mcpack` con el nombre del GIF original.

## Ejemplos de GIF

Estos ejemplos se muestran dentro del mismo marco del inventario que utiliza el conversor. Haz clic en cada imagen para abrir su fuente original.

| Gojo | Alya | Jujutsu Kaisen |
|---|---|---|
| [![Gojo dentro del inventario](docs/examples/gojo-inventory.gif)](https://media.tenor.com/qIZslqOWJFkAAAA1/gojo-gojo-satoru.webp) | [![Alya dentro del inventario](docs/examples/alya-inventory.gif)](https://media.tenor.com/bU9zeQJYSNgAAAAm/alya.webp) | [![Jujutsu Kaisen dentro del inventario](docs/examples/jujutsu-kaisen-inventory.gif)](https://media.tenor.com/SS4Imajfec8AAAAM/jujutsu-kaisen-jjk.gif) |

| Gato | Alya Tokidoki | Demo incluida |
|---|---|---|
| [![Gato cute dentro del inventario](docs/examples/cat-cute-inventory.gif)](https://media.tenor.com/4uuN434wYAQAAAAM/cat-cute.gif) | [![Alya Tokidoki dentro del inventario](docs/examples/alya-tokidoki-inventory.gif)](https://media.tenor.com/Tq4b45oTspcAAAA1/alya-tokidoki-bosotto-russiago-de-dereru-tonari-no-alya-san.webp) | [![AalyaCorriendo dentro del inventario](docs/media/android-preview-aalya.gif)](docs/media/AalyaCorriendo-original.gif) |

Los GIFs de Tenor son referencias externas proporcionadas para probar el proyecto. Sus derechos pertenecen a sus respectivos autores y plataformas.

## Estructura del proyecto

- `main.py`: aplicación de escritorio.
- `converter.py`: conversión del GIF a `.mcpack`.
- `android/`: aplicación Android.
- `template/`: plantilla de la interfaz de Minecraft.
- `docs/`: capturas, demos y ejemplos.

## Demo original incluida

[Descargar AalyaCorriendo-original.gif](docs/media/AalyaCorriendo-original.gif)

La demo incluida se utiliza para mostrar la vista previa real del conversor y del inventario animado.
