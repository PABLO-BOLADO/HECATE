from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class DescribeRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class DescribeResponse(_message.Message):
    __slots__ = ("node_id", "model", "d_model", "layers", "tokenizer_frame_dim", "tokenizer_vocab_size", "device", "dtype_bytes")
    NODE_ID_FIELD_NUMBER: _ClassVar[int]
    MODEL_FIELD_NUMBER: _ClassVar[int]
    D_MODEL_FIELD_NUMBER: _ClassVar[int]
    LAYERS_FIELD_NUMBER: _ClassVar[int]
    TOKENIZER_FRAME_DIM_FIELD_NUMBER: _ClassVar[int]
    TOKENIZER_VOCAB_SIZE_FIELD_NUMBER: _ClassVar[int]
    DEVICE_FIELD_NUMBER: _ClassVar[int]
    DTYPE_BYTES_FIELD_NUMBER: _ClassVar[int]
    node_id: str
    model: str
    d_model: int
    layers: _containers.RepeatedCompositeFieldContainer[LayerRange]
    tokenizer_frame_dim: int
    tokenizer_vocab_size: int
    device: str
    dtype_bytes: int
    def __init__(self, node_id: _Optional[str] = ..., model: _Optional[str] = ..., d_model: _Optional[int] = ..., layers: _Optional[_Iterable[_Union[LayerRange, _Mapping]]] = ..., tokenizer_frame_dim: _Optional[int] = ..., tokenizer_vocab_size: _Optional[int] = ..., device: _Optional[str] = ..., dtype_bytes: _Optional[int] = ...) -> None: ...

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
