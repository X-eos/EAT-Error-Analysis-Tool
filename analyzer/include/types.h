/*
 * types.h - Data types of the Mini C language.
 */
#ifndef EAT_TYPES_H
#define EAT_TYPES_H

typedef enum {
    TY_UNKNOWN = 0, /* type could not be determined (after an error) */
    TY_VOID,
    TY_INT,
    TY_FLOAT,
    TY_CHAR,
    TY_STRING       /* only string literals have this type */
} DataType;

const char *type_name(DataType t);
int type_is_numeric(DataType t);
int type_is_integral(DataType t);

#endif
