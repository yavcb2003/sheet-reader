# Lector de partituras

Programa local para Windows que lee un PDF de piano impreso, muestra la partitura y la reproduce compás a compás. Si faltan el tempo, el compás, la tonalidad o la anacrusa, se pueden escribir a mano.

El PDF no se envía a ningún servidor. Los que ya se han leído quedan guardados en este equipo y se pueden volver a abrir desde la pantalla inicial, sin repetir el reconocimiento.

## Requisitos

- Python 3.11 o posterior
- Node.js 20 o posterior, para construir la interfaz
- Para leer PDFs, uno de estos motores:
  - [Audiveris 5](https://github.com/Audiveris/audiveris/releases), recomendado para piano. En Windows: `winget install --id audiveris.org.Audiveris -e`. Si no queda en el PATH, define `AUDIVERIS_PATH` con la ruta de `Audiveris.exe`.
  - oemer, con `pip install -e ".[omr]"`. La primera lectura descarga unos 100 MB de modelos. En partituras de varias páginas es menos fiable que Audiveris.

## Arranque

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
cd frontend
npm install
npm run build
cd ..
npm start
```

Se abre en el navegador, en `http://127.0.0.1:8765`. Al iniciar sesión en Windows el servidor ya está en marcha, así que basta con abrir esa dirección. Para el desarrollo de la interfaz:

```powershell
python -m sheet_reader --no-window
cd frontend
npm run dev
```

La interfaz de desarrollo queda en `http://127.0.0.1:5173` y habla con el servidor de `http://127.0.0.1:8765`.

## Uso

- **Continua**: suena desde el compás actual hasta el final. El compás activo se resalta.
- **Estudio**: suena solo ese compás y se para. Con «Repetir compás» entra en bucle.
- **Nombres**: Ocultar, Do re mi, o letras (C D E). «Con octava» añade el número, por ejemplo do4.
- Espacio reproduce o pausa. Las flechas cambian de compás. También se puede pulsar un compás en la partitura.
- El tempo se aplica al soltar el campo. Si la partitura trae cambios de tempo, se conservan en proporción al tempo inicial.
- Una ligadura entre dos notas iguales se sostiene como un solo sonido.
- Si la partitura impresa lleva un 8va, se dibuja en la partitura y esas notas suenan una octava más alta. Se detecta solo, en cada PDF.

La primera vez que se pulsa Oír hace falta conexión: el sonido de piano se descarga y no va incluido en el proyecto.

## Límites

El reconocimiento se equivoca en notas, articulaciones y pedales. Esta versión no edita nota a nota; el PDF original se muestra al lado para comparar. Las notas mal leídas se oyen tal como quedaron transcritas.

## Licencia

[MIT](LICENSE).
