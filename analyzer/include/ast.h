/*
 * ast.h - Abstract syntax tree built by the parser.
 *
 * The parser only builds the tree; the semantic and logical analyzers walk
 * it afterwards. Lists (statements, declarators, printf arguments) are
 * chained through the `next` pointer.
 */
#ifndef EAT_AST_H
#define EAT_AST_H

#include <stddef.h>
#include "types.h"

struct Symbol;

typedef enum {
    /* structure */
    N_PROGRAM,      /* a = first unit */
    N_FUNC,         /* name, dtype = return type, a = body (N_BLOCK) */
    N_BLOCK,        /* a = first statement */

    /* statements */
    N_DECL,         /* dtype = declared type, a = first N_VAR */
    N_VAR,          /* name, a = initializer (may be NULL) */
    N_EXPR_STMT,    /* a = expression */
    N_IF,           /* a = cond, b = then, c = else */
    N_WHILE,        /* a = cond, b = body */
    N_FOR,          /* a = init stmt, b = cond, c = step, d = body */
    N_RETURN,       /* a = value (may be NULL) */
    N_BREAK,
    N_CONTINUE,
    N_PRINTF,       /* a = first argument */
    N_EMPTY,        /* lone ';' */

    /* expressions */
    N_ASSIGN,       /* name = target, op, a = value (NULL after an error) */
    N_BINARY,       /* op, a = left, b = right */
    N_UNARY,        /* op, a = operand */
    N_INCDEC,       /* name, op (OP_INC/OP_DEC), prefix flag */
    N_IDENT,        /* name */
    N_INT_LIT,      /* text, ival */
    N_FLOAT_LIT,    /* text, fval */
    N_CHAR_LIT,     /* text, ival */
    N_STRING_LIT    /* text (with quotes) */
} NodeKind;

typedef enum {
    OP_NONE = 0,
    OP_ADD, OP_SUB, OP_MUL, OP_DIV, OP_MOD,
    OP_LT, OP_GT, OP_LE, OP_GE, OP_EQ, OP_NE,
    OP_AND, OP_OR, OP_NOT, OP_NEG, OP_POS,
    OP_ASSIGN, OP_ADD_ASSIGN, OP_SUB_ASSIGN, OP_MUL_ASSIGN,
    OP_DIV_ASSIGN, OP_MOD_ASSIGN,
    OP_INC, OP_DEC
} Op;

typedef struct Node {
    NodeKind kind;
    int line;
    int col;
    Op op;
    char *name;             /* identifiers, variables, functions */
    char *text;             /* literal spelling */
    long ival;
    double fval;
    DataType dtype;         /* declared type, or computed by semantic pass */
    unsigned parenthesized : 1;
    unsigned keyword_name  : 1;   /* declarator used a reserved word */
    unsigned prefix        : 1;   /* ++x rather than x++ */
    struct Symbol *sym;     /* resolved by the semantic pass */
    struct Node *a, *b, *c, *d;
    struct Node *next;
} Node;

Node *ast_new(NodeKind kind, int line, int col);
Node *ast_append(Node *list, Node *item);   /* returns head of list */
void  ast_free(Node *node);

/* literal constructors (take ownership of text) */
Node *ast_int_lit(char *text, int line, int col);
Node *ast_float_lit(char *text, int line, int col);
Node *ast_char_lit(char *text, int line, int col);
Node *ast_string_lit(char *text, int line, int col);

/* helpers shared by the analyzers */
int         ast_const_eval(const Node *expr, double *out);
int         ast_is_binary_assign_op(Op op);
const char *ast_op_symbol(Op op);
const char *ast_stmt_keyword(const Node *stmt);
void        ast_to_string(const Node *expr, char *buf, size_t size);

#endif
