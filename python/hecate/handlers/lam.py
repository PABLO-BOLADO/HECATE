"""Handler of an action model (LAM): an image and an instruction in, a robot action out.

``preparar`` writes the instruction in the question form a vision-language-action model is
trained on. ``traducir`` takes the action the model returns —seven numbers: three of
translation, three of rotation and the gripper— and says it in words, because the tissue
composes text. The numbers travel beside the text untouched.
"""

from __future__ import annotations

from typing import Final

from hecate.handlers.base import Entrada, HandlerError, Salida, TipoDeEntrada, TipoDeSalida

#: The seven degrees of freedom of the action, in the order the model returns them.
GRADOS: Final[tuple[str, ...]] = ("dx", "dy", "dz", "droll", "dpitch", "dyaw", "gripper")


def pregunta_de_accion(instruccion: str) -> str:
    """The prompt of an action model for one instruction."""
    limpia = instruccion.strip().rstrip(".?!")
    return f"In: What action should the robot take to {limpia.lower()}?\nOut:"


class HandlerLam:
    """Image and text -> action."""

    tipo_de_modelo: str = "LAM"
    entrada: TipoDeEntrada = "imagen_y_texto"
    salida: TipoDeSalida = "accion"

    def preparar(self, entrada: Entrada) -> dict[str, object]:
        if not entrada.imagen:
            raise HandlerError("an action model needs the bytes of an image")
        if not entrada.texto or not entrada.texto.strip():
            raise HandlerError("an action model needs an instruction")
        return {"imagen": entrada.imagen, "pregunta": pregunta_de_accion(entrada.texto)}

    def traducir(self, crudo: dict[str, object]) -> Salida:
        accion = crudo.get("accion")
        if not isinstance(accion, (list, tuple)) or len(accion) != len(GRADOS):
            raise HandlerError(f"the model did not return an action of {len(GRADOS)} numbers")
        valores: list[float] = []
        for valor in accion:
            if isinstance(valor, bool) or not isinstance(valor, (int, float)):
                raise HandlerError("the action carries something that is not a number")
            valores.append(float(valor))
        pinza = "close" if valores[6] < 0.5 else "open"
        partes = ", ".join(
            f"{nombre} {valor:+.4f}" for nombre, valor in zip(GRADOS[:6], valores[:6], strict=True)
        )
        texto = f"Move the end effector by {partes}; {pinza} the gripper ({valores[6]:.2f})."
        return Salida(tipo="accion", texto=texto, accion=tuple(valores))
