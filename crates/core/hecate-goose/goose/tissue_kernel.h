#pragma once
#include <stdint.h>
#if (defined(__GNUC__) || defined(__clang__)) && !defined(__TINYC__)
#define GS_ALIGN1 __attribute__((aligned(1)))
#else
#define GS_ALIGN1
#endif
typedef int16_t gs_i16 GS_ALIGN1;
typedef int32_t gs_i32 GS_ALIGN1;
typedef int64_t gs_i64 GS_ALIGN1;
typedef uint16_t gs_u16 GS_ALIGN1;
typedef uint32_t gs_u32 GS_ALIGN1;
typedef uint64_t gs_u64 GS_ALIGN1;
typedef float gs_f32 GS_ALIGN1;
typedef double gs_f64 GS_ALIGN1;
typedef struct gs_stack gs_stack;
#pragma pack(push, 1)
typedef struct { uint8_t *base; int64_t len; } gs_rhdr;
typedef struct { gs_rhdr *hdr; gs_stack *stk; } gs_rref;
typedef struct { gs_rhdr *hdr; gs_stack *stk; gs_rhdr *fl; gs_stack *flstk; } gs_pref;

typedef struct { double e[23]; } a23_f64;

typedef struct { uint64_t e[20]; } a20_u64;

typedef struct { uint64_t e[28]; } a28_u64;

typedef struct { uint64_t e[1392]; } a1392_u64;

typedef struct { uint8_t *data; int64_t len; } sl_u8;

typedef struct { sl_u8 e[28]; } a28_sl_u8;

typedef struct Span_g Span_g;
typedef struct { Span_g *data; int64_t len; } sl_Span_g;

struct Span_g {
    int32_t at_g;
    int32_t len_g;
};

typedef struct { gs_i32 *data; int64_t len; } sl_i32;

typedef struct ByteSet_g ByteSet_g;
typedef ByteSet_g *r_ByteSet_g GS_ALIGN1;
typedef struct { uint8_t e[256]; } a256_b;

typedef struct { uint8_t e[3]; } a3_u8;

typedef struct { uint8_t e[16]; } a16_u8;

struct ByteSet_g {
    a256_b members_g;
    uint8_t kind_g;
    uint8_t invert_g;
    a3_u8 bytes_g;
    a16_u8 lo_g;
    a16_u8 hi_g;
};

typedef gs_i32 *r_i32 GS_ALIGN1;
typedef gs_i64 *r_i64 GS_ALIGN1;
#pragma pack(pop)

#ifdef __cplusplus
extern "C" {
#endif
void goose_init(int argc, char **argv);
void goose_exit(void);
gs_i32 hecate_same_answer(sl_u8 gs_export_arg0, sl_u8 gs_export_arg1);
gs_i32 hecate_agreement(sl_u8 gs_export_arg0_2, sl_i32 gs_export_arg1_2, sl_i32 gs_export_arg2);
gs_i32 hecate_judge(sl_u8 gs_export_arg0_3, sl_i32 gs_export_arg1_3, sl_i32 gs_export_arg2_2, sl_i32 gs_export_arg3, gs_i32 gs_export_arg4, sl_i32 gs_export_arg5);
gs_i32 hecate_shrugs(sl_u8 gs_export_arg0_4, sl_i32 gs_export_arg1_4, sl_i32 gs_export_arg2_3);
gs_i32 hecate_conclusions(sl_u8 gs_export_arg0_5, sl_i32 gs_export_arg1_5, sl_i32 gs_export_arg2_4);
#ifdef __cplusplus
}
#endif
