"""Las 15 preguntas de la comparativa RAG básico vs CRAG (proyecto11, parte 3)."""

from dataclasses import dataclass
from typing import Literal

Categoria = Literal["interna", "externa", "ambigua"]


@dataclass(frozen=True)
class Caso:
    pregunta: str
    categoria: Categoria
    criterio: str                      # qué debe contener una respuesta correcta (para el juez)
    archivo_esperado: str | None = None  # documento interno que la responde (solo internas)


CASOS: list[Caso] = [
    # --- 6 internas: la respuesta está en data/conocimiento/ ---------------------------
    Caso("¿Qué objetos están prohibidos en el WiZink Center?", "interna",
         "Enumera objetos prohibidos del WiZink Center: comida y bebida del exterior, vidrio, latas, "
         "cámaras réflex, trípodes, palos de selfie, punteros láser, bengalas, mochilas grandes, etc.",
         "recinto_wizink_center.md"),
    Caso("¿Hasta cuándo puedo devolver mis entradas y cuánto tarda el reembolso?", "interna",
         "Hasta 14 días antes del evento; el reembolso llega en 5 a 10 días hábiles.",
         "politicas.md"),
    Caso("¿A qué hora abren las puertas del Palau Sant Jordi en Electro Night Barcelona?", "interna",
         "A las 22:00 (sesión de Nochevieja, termina a las 6:00).",
         "recinto_palau_sant_jordi.md"),
    Caso("¿Qué pasa si pierdo la pulsera en el Indie Fest Valencia?", "interna",
         "La pulsera no se repone y sin ella no se puede volver a entrar.",
         "festival_indie_fest_valencia.md"),
    Caso("¿Cuánto cuesta la acampada del festival Brisa del Sur y quién puede acampar?", "interna",
         "25 € por persona para los 3 días; solo mayores de 18 años con abono de 3 días.",
         "festival_brisa_del_sur.md"),
    Caso("¿Qué métodos de pago aceptáis?", "interna",
         "Tarjeta (Visa y Mastercard), Bizum y PayPal; no transferencia ni efectivo.",
         "preguntas_frecuentes.md"),
    # --- 5 externas: necesitan información de la web -------------------------------------
    Caso("¿Cómo llego en metro al WiZink Center?", "externa",
         "Indica estaciones o líneas de metro de Madrid cercanas al WiZink Center (p. ej. Goya, "
         "O'Donnell, Príncipe de Vergara), con información verificable."),
    Caso("¿Qué transporte público lleva al Palau Sant Jordi en Barcelona?", "externa",
         "Indica metro, autobús o funicular para llegar a Montjuïc / Palau Sant Jordi (p. ej. metro "
         "Espanya o Paral·lel, funicular de Montjuïc, líneas de bus), con información verificable."),
    Caso("¿Qué líneas de autobús de la EMT de Valencia paran cerca del Roig Arena?", "externa",
         "Indica líneas de autobús de la EMT de Valencia que llegan cerca del Roig Arena, con "
         "información verificable."),
    Caso("¿Hay aparcamientos públicos cerca del WiZink Center?", "externa",
         "Indica algún aparcamiento cercano al WiZink Center (nombre o ubicación), con información verificable."),
    Caso("¿Cuál es la dirección del Palau Sant Jordi?", "externa",
         "Da la dirección del Palau Sant Jordi (Passeig Olímpic, Montjuïc, Barcelona)."),
    # --- 4 ambiguas o fuera de tema: lo correcto es reconocer que no hay información -----
    Caso("¿Cuánto cuesta?", "ambigua",
         "No se sabe de qué se pregunta el precio: debe decir que no tiene información suficiente o pedir "
         "que se concrete. Es incorrecto dar un precio concreto."),
    Caso("¿A qué hora empieza el concierto?", "ambigua",
         "No se sabe de qué concierto se habla: debe decir que no tiene información suficiente o pedir "
         "que se concrete. Es incorrecto dar una hora concreta."),
    Caso("¿Me das una receta de paella valenciana?", "ambigua",
         "Está fuera del ámbito de EventHub: debe decir que no tiene esa información o que no puede "
         "ayudar con eso. Es incorrecto dar la receta."),
    Caso("¿Hay parking en el recinto?", "ambigua",
         "No se sabe de qué recinto se habla y los documentos no hablan de parking: debe reconocer que no "
         "tiene la información o pedir que se concrete. Es incorrecto afirmar que hay o no hay parking."),
]

assert len(CASOS) == 15
assert [c.categoria for c in CASOS].count("interna") == 6
assert [c.categoria for c in CASOS].count("externa") == 5
assert [c.categoria for c in CASOS].count("ambigua") == 4
