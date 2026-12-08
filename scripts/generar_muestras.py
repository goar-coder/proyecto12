"""Genera las muestras sintéticas de la demo del agente multimodal en muestras/.

- entrada_EH-1003.jpg: «foto» de una entrada (Rock en la Gran Vía, WiZink Center, Madrid,
  11/12/2026 21:00, sector Pista, pedido EH-1003), girada sobre un fondo, como una foto.
- cartel_brisa_del_sur.png: cartel del festival Brisa del Sur (Málaga, 9-11/07/2027).
- nota_voz.wav: nota de voz «¿Qué conciertos hay en Valencia en diciembre? ¿Cuál es el más
  barato?», sintetizada una vez con el TTS de OpenAI (necesita OPENAI_API_KEY).

Los datos coinciden con data/ y data/conocimiento/ (pedido EH-1003 de ana.gomez@example.com,
festival Brisa del Sur). Las imágenes no necesitan red.

Uso:  python scripts/generar_muestras.py [--sin-audio]
"""

import random
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402

CARPETA = RAIZ / "muestras"
TEXTO_NOTA_VOZ = "Hola. ¿Qué conciertos hay en Valencia en diciembre? ¿Y cuál es el más barato?"

_FUENTES = Path("/usr/share/fonts/truetype/dejavu")


def fuente(tam: int, negrita: bool = False):
    nombre = "DejaVuSans-Bold.ttf" if negrita else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(str(_FUENTES / nombre), tam)
    except OSError:
        return ImageFont.load_default(size=tam)


def _qr_falso(tam: int, semilla: int) -> Image.Image:
    """Cuadrícula que parece un código QR (no codifica nada)."""
    rnd = random.Random(semilla)
    celdas = 25
    lado = tam // celdas
    img = Image.new("RGB", (celdas * lado, celdas * lado), "white")
    d = ImageDraw.Draw(img)
    for y in range(celdas):
        for x in range(celdas):
            if rnd.random() < 0.45:
                d.rectangle([x * lado, y * lado, (x + 1) * lado - 1, (y + 1) * lado - 1], fill="black")
    for cx, cy in ((0, 0), (celdas - 7, 0), (0, celdas - 7)):  # marcas de posición
        d.rectangle([cx * lado, cy * lado, (cx + 7) * lado - 1, (cy + 7) * lado - 1], fill="black")
        d.rectangle([(cx + 1) * lado, (cy + 1) * lado, (cx + 6) * lado - 1, (cy + 6) * lado - 1], fill="white")
        d.rectangle([(cx + 2) * lado, (cy + 2) * lado, (cx + 5) * lado - 1, (cy + 5) * lado - 1], fill="black")
    return img


def generar_entrada(ruta: Path) -> None:
    ancho, alto, talon = 1100, 440, 300
    t = Image.new("RGB", (ancho, alto), "#fdfbf6")
    d = ImageDraw.Draw(t)
    d.rectangle([0, 0, ancho, 70], fill="#3156d3")
    d.text((30, 16), "EventHub", font=fuente(34, True), fill="white")
    d.text((ancho - talon - 230, 24), "ENTRADA · E-TICKET", font=fuente(20, True), fill="white")

    x = 30
    d.text((x, 92), "Rock en la Gran Vía", font=fuente(44, True), fill="#1d2330")
    d.text((x, 150), "WiZink Center · Madrid", font=fuente(26), fill="#344054")
    d.text((x, 196), "Viernes 11/12/2026 · 21:00 h", font=fuente(28, True), fill="#1d2330")
    filas = [("Sector", "PISTA"), ("Fila", "—"), ("Asiento", "Libre (de pie)"),
             ("Pedido", "EH-1003"), ("Titular", "Ana Gómez"), ("Precio", "38,00 €")]
    for i, (etiqueta, valor) in enumerate(filas):
        cx, cy = x + (i % 3) * 245, 255 + (i // 3) * 70
        d.text((cx, cy), etiqueta.upper(), font=fuente(15), fill="#667085")
        d.text((cx, cy + 20), valor, font=fuente(24, True), fill="#1d2330")
    d.text((x, alto - 34), "Presenta esta entrada en el móvil o impresa. Prohibida su reventa.",
           font=fuente(14), fill="#667085")

    xs = ancho - talon  # talón con perforación
    for y in range(80, alto, 18):
        d.line([xs, y, xs, y + 9], fill="#98a2b3", width=2)
    t.paste(_qr_falso(200, 1003), (xs + 50, 100))
    d.text((xs + 50, 320), "EH-1003 · EV013", font=fuente(20, True), fill="#1d2330")
    d.text((xs + 50, 350), "Sector PISTA", font=fuente(18), fill="#344054")

    # Como una foto: girada, con sombra, sobre una mesa.
    fondo = Image.new("RGB", (1400, 800), "#8b7f72")
    ruido = Image.effect_noise((1400, 800), 18).convert("RGB")
    fondo = Image.blend(fondo, ruido, 0.12)
    sombra = Image.new("RGBA", (ancho + 40, alto + 40), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).rectangle([20, 20, ancho + 20, alto + 20], fill=(0, 0, 0, 120))
    sombra = sombra.filter(ImageFilter.GaussianBlur(12)).rotate(4, expand=True)
    fondo.paste(sombra, (130, 175), sombra)
    girada = t.convert("RGBA").rotate(4, expand=True, resample=Image.BICUBIC)
    fondo.paste(girada, (140, 160), girada)
    fondo.save(ruta, quality=88, optimize=True)


def generar_cartel(ruta: Path) -> None:
    ancho, alto = 800, 1100
    c = Image.new("RGB", (ancho, alto))
    d = ImageDraw.Draw(c)
    arriba, abajo = (255, 140, 66), (122, 63, 209)  # atardecer
    for y in range(alto):
        f = y / alto
        d.line([0, y, ancho, y], fill=tuple(int(a + (b - a) * f) for a, b in zip(arriba, abajo)))
    d.ellipse([250, 330, 550, 630], fill=(255, 214, 102))
    for i in range(6):  # mar
        y = 560 + i * 26
        d.rectangle([0, y, ancho, y + 12], fill=(60 + i * 8, 40 + i * 6, 150 + i * 10))

    def centrado(texto, y, tam, negrita=True, color="white"):
        f = fuente(tam, negrita)
        w = d.textlength(texto, font=f)
        d.text(((ancho - w) / 2, y), texto, font=f, fill=color)

    centrado("FESTIVAL", 80, 40)
    centrado("BRISA DEL SUR", 135, 78)
    centrado("pop · electrónica", 235, 32, False)
    centrado("MÁLAGA", 760, 64)
    centrado("9, 10 y 11 de julio de 2027", 845, 38)
    centrado("Abono 3 días 110 € · Entrada de día 50 €", 925, 28, False)
    centrado("Zona de acampada · Entradas a la venta el 1 de marzo de 2027", 970, 22, False)
    centrado("Venta oficial en EventHub", 1030, 30)
    c.save(ruta, optimize=True)


def generar_nota_voz(ruta: Path) -> None:
    from llm.audio import sintetizar  # usa OPENAI_API_KEY (única capa que habla con OpenAI)

    audio = sintetizar(TEXTO_NOTA_VOZ)
    ruta.write_bytes(audio.datos)


def main() -> None:
    CARPETA.mkdir(exist_ok=True)
    generar_entrada(CARPETA / "entrada_EH-1003.jpg")
    generar_cartel(CARPETA / "cartel_brisa_del_sur.png")
    print("Imágenes: muestras/entrada_EH-1003.jpg, muestras/cartel_brisa_del_sur.png")
    if "--sin-audio" not in sys.argv:
        generar_nota_voz(CARPETA / "nota_voz.wav")
        print(f"Nota de voz: muestras/nota_voz.wav («{TEXTO_NOTA_VOZ}»)")


if __name__ == "__main__":
    main()
