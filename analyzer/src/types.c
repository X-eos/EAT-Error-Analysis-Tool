/*
 * types.c - Data type helpers.
 */
#include "types.h"

const char *type_name(DataType t)
{
    switch (t) {
    case TY_VOID:   return "void";
    case TY_INT:    return "int";
    case TY_FLOAT:  return "float";
    case TY_CHAR:   return "char";
    case TY_STRING: return "string";
    default:        return "unknown";
    }
}

int type_is_numeric(DataType t)
{
    return t == TY_INT || t == TY_FLOAT || t == TY_CHAR;
}

int type_is_integral(DataType t)
{
    return t == TY_INT || t == TY_CHAR;
}
