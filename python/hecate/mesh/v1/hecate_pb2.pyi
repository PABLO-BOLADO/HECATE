from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class NodeProfile(_message.Message):
    __slots__ = ("node_id", "vram_gb", "ram_gb", "npu_tops", "latency_ms", "has_telomerase", "local_models", "extension_score", "harness_policy")
    NODE_ID_FIELD_NUMBER: _ClassVar[int]
    VRAM_GB_FIELD_NUMBER: _ClassVar[int]
    RAM_GB_FIELD_NUMBER: _ClassVar[int]
    NPU_TOPS_FIELD_NUMBER: _ClassVar[int]
    LATENCY_MS_FIELD_NUMBER: _ClassVar[int]
    HAS_TELOMERASE_FIELD_NUMBER: _ClassVar[int]
    LOCAL_MODELS_FIELD_NUMBER: _ClassVar[int]
    EXTENSION_SCORE_FIELD_NUMBER: _ClassVar[int]
    HARNESS_POLICY_FIELD_NUMBER: _ClassVar[int]
    node_id: str
    vram_gb: float
    ram_gb: float
    npu_tops: float
    latency_ms: float
    has_telomerase: bool
    local_models: _containers.RepeatedScalarFieldContainer[str]
    extension_score: float
    harness_policy: str
    def __init__(self, node_id: _Optional[str] = ..., vram_gb: _Optional[float] = ..., ram_gb: _Optional[float] = ..., npu_tops: _Optional[float] = ..., latency_ms: _Optional[float] = ..., has_telomerase: _Optional[bool] = ..., local_models: _Optional[_Iterable[str]] = ..., extension_score: _Optional[float] = ..., harness_policy: _Optional[str] = ...) -> None: ...

class ProfileRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class DescribeRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class DescribeResponse(_message.Message):
    __slots__ = ("node_id", "model", "d_model", "layers", "tokenizer_frame_dim", "tokenizer_vocab_size", "device", "dtype_bytes", "expert_id", "adapter_id")
    NODE_ID_FIELD_NUMBER: _ClassVar[int]
    MODEL_FIELD_NUMBER: _ClassVar[int]
    D_MODEL_FIELD_NUMBER: _ClassVar[int]
    LAYERS_FIELD_NUMBER: _ClassVar[int]
    TOKENIZER_FRAME_DIM_FIELD_NUMBER: _ClassVar[int]
    TOKENIZER_VOCAB_SIZE_FIELD_NUMBER: _ClassVar[int]
    DEVICE_FIELD_NUMBER: _ClassVar[int]
    DTYPE_BYTES_FIELD_NUMBER: _ClassVar[int]
    EXPERT_ID_FIELD_NUMBER: _ClassVar[int]
    ADAPTER_ID_FIELD_NUMBER: _ClassVar[int]
    node_id: str
    model: str
    d_model: int
    layers: _containers.RepeatedCompositeFieldContainer[LayerRange]
    tokenizer_frame_dim: int
    tokenizer_vocab_size: int
    device: str
    dtype_bytes: int
    expert_id: str
    adapter_id: str
    def __init__(self, node_id: _Optional[str] = ..., model: _Optional[str] = ..., d_model: _Optional[int] = ..., layers: _Optional[_Iterable[_Union[LayerRange, _Mapping]]] = ..., tokenizer_frame_dim: _Optional[int] = ..., tokenizer_vocab_size: _Optional[int] = ..., device: _Optional[str] = ..., dtype_bytes: _Optional[int] = ..., expert_id: _Optional[str] = ..., adapter_id: _Optional[str] = ...) -> None: ...

class LayerRange(_message.Message):
    __slots__ = ("first", "last")
    FIRST_FIELD_NUMBER: _ClassVar[int]
    LAST_FIELD_NUMBER: _ClassVar[int]
    first: int
    last: int
    def __init__(self, first: _Optional[int] = ..., last: _Optional[int] = ...) -> None: ...

class HealthRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class HealthResponse(_message.Message):
    __slots__ = ("alive", "load", "latency_ms", "served_requests", "failed_requests")
    ALIVE_FIELD_NUMBER: _ClassVar[int]
    LOAD_FIELD_NUMBER: _ClassVar[int]
    LATENCY_MS_FIELD_NUMBER: _ClassVar[int]
    SERVED_REQUESTS_FIELD_NUMBER: _ClassVar[int]
    FAILED_REQUESTS_FIELD_NUMBER: _ClassVar[int]
    alive: bool
    load: float
    latency_ms: float
    served_requests: int
    failed_requests: int
    def __init__(self, alive: _Optional[bool] = ..., load: _Optional[float] = ..., latency_ms: _Optional[float] = ..., served_requests: _Optional[int] = ..., failed_requests: _Optional[int] = ...) -> None: ...

class ForwardRequest(_message.Message):
    __slots__ = ("request_id", "layer_start", "token_count", "d_model", "activations", "want_trace")
    REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    LAYER_START_FIELD_NUMBER: _ClassVar[int]
    TOKEN_COUNT_FIELD_NUMBER: _ClassVar[int]
    D_MODEL_FIELD_NUMBER: _ClassVar[int]
    ACTIVATIONS_FIELD_NUMBER: _ClassVar[int]
    WANT_TRACE_FIELD_NUMBER: _ClassVar[int]
    request_id: str
    layer_start: int
    token_count: int
    d_model: int
    activations: bytes
    want_trace: bool
    def __init__(self, request_id: _Optional[str] = ..., layer_start: _Optional[int] = ..., token_count: _Optional[int] = ..., d_model: _Optional[int] = ..., activations: _Optional[bytes] = ..., want_trace: _Optional[bool] = ...) -> None: ...

class ForwardResponse(_message.Message):
    __slots__ = ("request_id", "token_count", "d_model", "activations", "layer_end", "compute_ms", "trace")
    REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    TOKEN_COUNT_FIELD_NUMBER: _ClassVar[int]
    D_MODEL_FIELD_NUMBER: _ClassVar[int]
    ACTIVATIONS_FIELD_NUMBER: _ClassVar[int]
    LAYER_END_FIELD_NUMBER: _ClassVar[int]
    COMPUTE_MS_FIELD_NUMBER: _ClassVar[int]
    TRACE_FIELD_NUMBER: _ClassVar[int]
    request_id: str
    token_count: int
    d_model: int
    activations: bytes
    layer_end: int
    compute_ms: float
    trace: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, request_id: _Optional[str] = ..., token_count: _Optional[int] = ..., d_model: _Optional[int] = ..., activations: _Optional[bytes] = ..., layer_end: _Optional[int] = ..., compute_ms: _Optional[float] = ..., trace: _Optional[_Iterable[str]] = ...) -> None: ...

class AdapterTensor(_message.Message):
    __slots__ = ("name", "shape", "data")
    NAME_FIELD_NUMBER: _ClassVar[int]
    SHAPE_FIELD_NUMBER: _ClassVar[int]
    DATA_FIELD_NUMBER: _ClassVar[int]
    name: str
    shape: _containers.RepeatedScalarFieldContainer[int]
    data: bytes
    def __init__(self, name: _Optional[str] = ..., shape: _Optional[_Iterable[int]] = ..., data: _Optional[bytes] = ...) -> None: ...

class AdapterPayload(_message.Message):
    __slots__ = ("adapter_id", "base_model", "node_id", "samples", "loss", "rank", "alpha", "tensors", "created_unix_ms")
    ADAPTER_ID_FIELD_NUMBER: _ClassVar[int]
    BASE_MODEL_FIELD_NUMBER: _ClassVar[int]
    NODE_ID_FIELD_NUMBER: _ClassVar[int]
    SAMPLES_FIELD_NUMBER: _ClassVar[int]
    LOSS_FIELD_NUMBER: _ClassVar[int]
    RANK_FIELD_NUMBER: _ClassVar[int]
    ALPHA_FIELD_NUMBER: _ClassVar[int]
    TENSORS_FIELD_NUMBER: _ClassVar[int]
    CREATED_UNIX_MS_FIELD_NUMBER: _ClassVar[int]
    adapter_id: str
    base_model: str
    node_id: str
    samples: int
    loss: float
    rank: int
    alpha: float
    tensors: _containers.RepeatedCompositeFieldContainer[AdapterTensor]
    created_unix_ms: int
    def __init__(self, adapter_id: _Optional[str] = ..., base_model: _Optional[str] = ..., node_id: _Optional[str] = ..., samples: _Optional[int] = ..., loss: _Optional[float] = ..., rank: _Optional[int] = ..., alpha: _Optional[float] = ..., tensors: _Optional[_Iterable[_Union[AdapterTensor, _Mapping]]] = ..., created_unix_ms: _Optional[int] = ...) -> None: ...

class ExtractRequest(_message.Message):
    __slots__ = ("adapter_id",)
    ADAPTER_ID_FIELD_NUMBER: _ClassVar[int]
    adapter_id: str
    def __init__(self, adapter_id: _Optional[str] = ...) -> None: ...

class MergeRequest(_message.Message):
    __slots__ = ("payloads", "adapter_id")
    PAYLOADS_FIELD_NUMBER: _ClassVar[int]
    ADAPTER_ID_FIELD_NUMBER: _ClassVar[int]
    payloads: _containers.RepeatedCompositeFieldContainer[AdapterPayload]
    adapter_id: str
    def __init__(self, payloads: _Optional[_Iterable[_Union[AdapterPayload, _Mapping]]] = ..., adapter_id: _Optional[str] = ...) -> None: ...

class ApplyRequest(_message.Message):
    __slots__ = ("payload", "scope")
    PAYLOAD_FIELD_NUMBER: _ClassVar[int]
    SCOPE_FIELD_NUMBER: _ClassVar[int]
    payload: AdapterPayload
    scope: str
    def __init__(self, payload: _Optional[_Union[AdapterPayload, _Mapping]] = ..., scope: _Optional[str] = ...) -> None: ...

class ApplyResponse(_message.Message):
    __slots__ = ("applied", "adapter_id", "tensors_touched", "parameter_count")
    APPLIED_FIELD_NUMBER: _ClassVar[int]
    ADAPTER_ID_FIELD_NUMBER: _ClassVar[int]
    TENSORS_TOUCHED_FIELD_NUMBER: _ClassVar[int]
    PARAMETER_COUNT_FIELD_NUMBER: _ClassVar[int]
    applied: bool
    adapter_id: str
    tensors_touched: int
    parameter_count: int
    def __init__(self, applied: _Optional[bool] = ..., adapter_id: _Optional[str] = ..., tensors_touched: _Optional[int] = ..., parameter_count: _Optional[int] = ...) -> None: ...

class StatsRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class TelomeraseStats(_message.Message):
    __slots__ = ("adapters", "extracted", "merged", "applied", "last_operation_ms")
    ADAPTERS_FIELD_NUMBER: _ClassVar[int]
    EXTRACTED_FIELD_NUMBER: _ClassVar[int]
    MERGED_FIELD_NUMBER: _ClassVar[int]
    APPLIED_FIELD_NUMBER: _ClassVar[int]
    LAST_OPERATION_MS_FIELD_NUMBER: _ClassVar[int]
    adapters: int
    extracted: int
    merged: int
    applied: int
    last_operation_ms: float
    def __init__(self, adapters: _Optional[int] = ..., extracted: _Optional[int] = ..., merged: _Optional[int] = ..., applied: _Optional[int] = ..., last_operation_ms: _Optional[float] = ...) -> None: ...
