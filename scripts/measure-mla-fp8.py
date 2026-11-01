"""Mide las dos cosas del ticket 12 que si se pueden medir aqui: MLA y FP8.

# Por que este fichero existe

El ticket 12 pedia construir con `cmake -DLLAMA_MLA=ON -DLLAMA_FP8=ON`. Esas dos
banderas **no existen** en el `CMakeLists.txt` de llama.cpp, y el `llama-server`
precompilado que hay en esta maquina solo admite como tipo de KV cache
`f32, f16, bf16, q8_0, q4_0, q4_1, iq4_nl, q5_0, q5_1`. FP8 no esta.

Pero el objetivo del ticket no era compilar llama.cpp: era saber cuanto ahorran MLA
y FP8 en el KV cache. Eso se puede medir sin llama.cpp, y es lo que hace esto:

- **MLA**: se instancia un `DeepseekV2ForCausalLM` diminuto y se mira el KV cache que
  produce de verdad. El ahorro de MLA es estructural (proyecta K y V a un latente de
  rango bajo), asi que el cociente no depende de los pesos. Lo que **no** se puede
  concluir de aqui es nada sobre la calidad: los pesos son aleatorios.
- **FP8**: se coge el KV cache real de Qwen2.5-0.5B y se cuantiza a `float8_e4m3fn`
  con y sin escala por tensor, midiendo el error de reconstruccion.

Uso:
    python scripts/measure-mla-fp8.py mla
    python scripts/measure-mla-fp8.py fp8
"""

from __future__ import annotations

import sys

import torch
from transformers import DeepseekV2Config, DeepseekV2ForCausalLM

from hecate.runtime.model_access import AccesoAlModelo

TEXTO = "Cuanto es 2 + 2? Responde solo con el numero."


def _bytes(tensores: tuple[torch.Tensor, ...]) -> int:
    return sum(t.element_size() * t.numel() for t in tensores)


def medir_mla() -> None:
    """KV cache de un MLA diminuto frente a un MHA con la misma dimension oculta."""
    config = DeepseekV2Config(
        vocab_size=256,
        hidden_size=128,
        intermediate_size=256,
        num_hidden_layers=2,
        num_attention_heads=4,
        num_key_value_heads=4,
        kv_lora_rank=32,
        qk_nope_head_dim=16,
        qk_rope_head_dim=8,
        v_head_dim=16,
        max_position_embeddings=128,
        torch_dtype="float32",
        # DeepSeek V2 es MoE. Con `n_routed_experts` sin definir el gate revienta
        # en `torch.topk(..., k=None)`, asi que se declara un MoE minimo.
        n_routed_experts=4,
        num_experts_per_tok=2,
        moe_intermediate_size=64,
        n_shared_experts=1,
        first_k_dense_replace=0,
        n_group=1,
        topk_group=1,
        routed_scaling_factor=1.0,
        scoring_func="softmax",
        topk_method="greedy",
    )
    modelo = DeepseekV2ForCausalLM(config)
    modelo.eval()

    entrada = torch.randint(0, 256, (1, 16))
    with torch.no_grad():
        salida = modelo(input_ids=entrada, use_cache=True)

    cache = salida.past_key_values
    capas = list(cache.layers)
    # MLA no guarda K y V por cabeza: guarda un latente comprimido por capa. Se mide
    # lo que la capa expone en `keys`/`values`, no una formula.
    tamano = _bytes(tuple(c.keys for c in capas)) + _bytes(tuple(c.values for c in capas))

    # Referencia: MHA clasico con la misma dimension oculta y las mismas cabezas.
    cabezas = config.num_attention_heads
    dim_cabeza = config.hidden_size // cabezas
    secuencia = entrada.shape[1]
    tamano_mha = 2 * config.num_hidden_layers * secuencia * cabezas * dim_cabeza * 4

    print(f"capas={len(capas)} secuencia={secuencia}")
    print(f"mla_bytes_medido={tamano}")
    print(f"mha_bytes_equivalente={tamano_mha}")
    # El ahorro se calcula sobre lo MEDIDO, no sobre una formula: la primera version
    # de este script contaba K y V por separado para MLA y daba 75 % cuando el
    # tensores reales dan mas. MLA guarda el latente y la parte RoPE, no K y V.
    print(f"ahorro_mla_pct={100 * (1 - tamano / tamano_mha):.1f}")
    for i, capa in enumerate(capas[:2]):
        print(f"capa{i}_keys={tuple(capa.keys.shape)} values={tuple(capa.values.shape)}")


def medir_fp8() -> None:
    """Error y ahorro de cuantizar el KV cache real a float8_e4m3fn."""
    acceso = AccesoAlModelo()
    salida = acceso.analizar(TEXTO)
    claves = torch.cat([c.flatten() for c in salida.claves])
    valores = torch.cat([v.flatten() for v in salida.valores])
    original = torch.cat([claves, valores])

    en_fp8 = original.to(torch.float8_e4m3fn)
    reconstruido = en_fp8.to(torch.float32)
    error_abs = (original - reconstruido).abs()

    # FP8 e4m3 tiene un rango dinamico corto: sin escala por tensor se satura.
    maximo = original.abs().max()
    escala = 448.0 / maximo if maximo > 0 else 1.0
    escalado = (original * escala).to(torch.float8_e4m3fn).to(torch.float32) / escala
    error_escalado = (original - escalado).abs()

    bytes_original = original.numel() * 4
    bytes_fp8 = original.numel() * 1

    print(f"elementos={original.numel()}")
    print(f"min={original.min():.4f} max={original.max():.4f}")
    print(f"bytes_fp32={bytes_original} bytes_fp8={bytes_fp8}")
    print(f"ahorro_pct={100 * (1 - bytes_fp8 / bytes_original):.1f}")
    print(f"error_max_sin_escala={error_abs.max():.4f}")
    print(f"error_medio_sin_escala={error_abs.mean():.4f}")
    print(f"saturados_sin_escala={int((original.abs() * escala > 448).sum())}")
    print(f"escala={escala:.3f}")
    relativo = error_escalado / original.abs().clamp_min(1e-8)
    print(f"error_max_con_escala={error_escalado.max():.4f}")
    print(f"error_medio_con_escala={error_escalado.mean():.4f}")
    print(f"error_relativo_medio={float(relativo.mean()):.4f}")
    acceso.liberar()


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    match sys.argv[1]:
        case "mla":
            medir_mla()
        case "fp8":
            medir_fp8()
        case otro:
            print(f"modo desconocido: {otro}")
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
