# ChouiUI GIF Converter

Convierte un GIF en un paquete `.mcpack` para Minecraft Bedrock.

El GIF aparece como una animación en el inventario del jugador.

## Cómo usarlo

1. Instala Python 3.8 o superior.
2. Instala las dependencias:

```bash
pip install -r requirements.txt
```

3. Ejecuta el programa:

```bash
python main.py
```

4. Selecciona un archivo `.gif`.
5. Pulsa el botón para crear el paquete `.mcpack`.
6. Importa el paquete en Minecraft Bedrock.

## Android

El proyecto Android está dentro de la carpeta `android/`.

```bash
cd android
./gradlew assembleRelease
```

## Qué incluye

- Conversión de GIF a `.mcpack`.
- Vista previa de la animación.
- Inventario animado para Survival y Creative.
- Botón hamburguesa para cambiar entre el inventario animado y el inventario creativo completo.
- Compatible con GIFs largos sin cortar sus frames.

## Carpetas importantes

- `converter.py`: lógica de conversión.
- `main.py`: aplicación de escritorio.
- `android/`: aplicación Android.
- `template/`: plantilla del paquete de Minecraft.
