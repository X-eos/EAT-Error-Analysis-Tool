/*
 * ast.c - AST construction and shared helpers.
 */
#include "ast.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

Node *ast_new(NodeKind kind, int line, int col)
{
    Node *n = calloc(1, sizeof *n);
    if (!n) {
        perror("eat");
        exit(2);
    }
    n->kind = kind;
    n->line = line;
    n->col = col;
    return n;
}

Node *ast_append(Node *list, Node *item)
{
    if (!item)
        return list;
    if (!list)
        return item;
    Node *tail = list;
    while (tail->next)
        tail = tail->next;
    tail->next = item;
    return list;
}

void ast_free(Node *n)
{
    while (n) {
        Node *next = n->next;
        ast_free(n->a);
        ast_free(n->b);
        ast_free(n->c);
        ast_free(n->d);
        free(n->name);
        free(n->text);
        free(n);
        n = next;
    }
}

/* ---- literals ---------------------------------------------------------- */

Node *ast_int_lit(char *text, int line, int col)
{
    Node *n = ast_new(N_INT_LIT, line, col);
    n->text = text;
    n->ival = strtol(text, NULL, 0);
    n->dtype = TY_INT;
    return n;
}

Node *ast_float_lit(char *text, int line, int col)
{
    Node *n = ast_new(N_FLOAT_LIT, line, col);
    n->text = text;
    n->fval = strtod(text, NULL);
    n->dtype = TY_FLOAT;
    return n;
}

static long char_value(const char *text)
{
    /* text looks like 'a' or '\n'; malformed constants were already reported */
    if (!text || text[0] != '\'' || text[1] == '\0')
        return 0;
    if (text[1] != '\\')
        return (unsigned char)text[1];
    switch (text[2]) {
    case 'n':  return '\n';
    case 't':  return '\t';
    case 'r':  return '\r';
    case '0':  return 0;
    case '\\': return '\\';
    case '\'': return '\'';
    case '"':  return '"';
    default:   return (unsigned char)text[2];
    }
}

Node *ast_char_lit(char *text, int line, int col)
{
    Node *n = ast_new(N_CHAR_LIT, line, col);
    n->text = text;
    n->ival = char_value(text);
    n->dtype = TY_CHAR;
    return n;
}

Node *ast_string_lit(char *text, int line, int col)
{
    Node *n = ast_new(N_STRING_LIT, line, col);
    n->text = text;
    n->dtype = TY_STRING;
    return n;
}

/* ---- constant folding --------------------------------------------------- */

int ast_const_eval(const Node *e, double *out)
{
    double l, r;
    if (!e)
        return 0;

    switch (e->kind) {
    case N_INT_LIT:
    case N_CHAR_LIT:
        *out = (double)e->ival;
        return 1;
    case N_FLOAT_LIT:
        *out = e->fval;
        return 1;
    case N_UNARY:
        if (!ast_const_eval(e->a, &l))
            return 0;
        switch (e->op) {
        case OP_NEG: *out = -l; return 1;
        case OP_POS: *out = l; return 1;
        case OP_NOT: *out = (l == 0); return 1;
        default:     return 0;
        }
    case N_BINARY:
        if (!ast_const_eval(e->a, &l) || !ast_const_eval(e->b, &r))
            return 0;
        switch (e->op) {
        case OP_ADD: *out = l + r; return 1;
        case OP_SUB: *out = l - r; return 1;
        case OP_MUL: *out = l * r; return 1;
        case OP_DIV:
            if (r == 0)
                return 0;
            *out = (e->dtype == TY_FLOAT) ? l / r : (double)((long)l / (long)r);
            return 1;
        case OP_MOD:
            if ((long)r == 0)
                return 0;
            *out = (double)((long)l % (long)r);
            return 1;
        case OP_LT:  *out = l <  r; return 1;
        case OP_GT:  *out = l >  r; return 1;
        case OP_LE:  *out = l <= r; return 1;
        case OP_GE:  *out = l >= r; return 1;
        case OP_EQ:  *out = l == r; return 1;
        case OP_NE:  *out = l != r; return 1;
        case OP_AND: *out = (l != 0) && (r != 0); return 1;
        case OP_OR:  *out = (l != 0) || (r != 0); return 1;
        default:     return 0;
        }
    default:
        return 0;
    }
}

/* ---- names ---------------------------------------------------------------- */

int ast_is_binary_assign_op(Op op)
{
    return op >= OP_ADD_ASSIGN && op <= OP_MOD_ASSIGN;
}

const char *ast_op_symbol(Op op)
{
    switch (op) {
    case OP_ADD: case OP_POS:   return "+";
    case OP_SUB: case OP_NEG:   return "-";
    case OP_MUL:                return "*";
    case OP_DIV:                return "/";
    case OP_MOD:                return "%";
    case OP_LT:                 return "<";
    case OP_GT:                 return ">";
    case OP_LE:                 return "<=";
    case OP_GE:                 return ">=";
    case OP_EQ:                 return "==";
    case OP_NE:                 return "!=";
    case OP_AND:                return "&&";
    case OP_OR:                 return "||";
    case OP_NOT:                return "!";
    case OP_ASSIGN:             return "=";
    case OP_ADD_ASSIGN:         return "+=";
    case OP_SUB_ASSIGN:         return "-=";
    case OP_MUL_ASSIGN:         return "*=";
    case OP_DIV_ASSIGN:         return "/=";
    case OP_MOD_ASSIGN:         return "%=";
    case OP_INC:                return "++";
    case OP_DEC:                return "--";
    default:                    return "?";
    }
}

const char *ast_stmt_keyword(const Node *s)
{
    if (!s)
        return "statement";
    switch (s->kind) {
    case N_IF:       return "if";
    case N_WHILE:    return "while";
    case N_FOR:      return "for";
    case N_RETURN:   return "return";
    case N_BREAK:    return "break";
    case N_CONTINUE: return "continue";
    default:         return "statement";
    }
}

/* ---- pretty printer for expressions (used in messages) -------------------- */

typedef struct {
    char *buf;
    size_t size;
    size_t len;
} StrBuf;

static void put(StrBuf *sb, const char *s)
{
    while (*s && sb->len + 1 < sb->size)
        sb->buf[sb->len++] = *s++;
    sb->buf[sb->len] = '\0';
}

static void print_expr(StrBuf *sb, const Node *e)
{
    if (!e) {
        put(sb, "...");
        return;
    }
    if (e->parenthesized)
        put(sb, "(");

    switch (e->kind) {
    case N_IDENT:
        put(sb, e->name);
        break;
    case N_INT_LIT: case N_FLOAT_LIT: case N_CHAR_LIT: case N_STRING_LIT:
        put(sb, e->text);
        break;
    case N_ASSIGN:
        put(sb, e->name);
        put(sb, " ");
        put(sb, ast_op_symbol(e->op));
        put(sb, " ");
        print_expr(sb, e->a);
        break;
    case N_BINARY:
        print_expr(sb, e->a);
        put(sb, " ");
        put(sb, ast_op_symbol(e->op));
        put(sb, " ");
        print_expr(sb, e->b);
        break;
    case N_UNARY:
        put(sb, ast_op_symbol(e->op));
        print_expr(sb, e->a);
        break;
    case N_INCDEC:
        if (e->prefix)
            put(sb, ast_op_symbol(e->op));
        put(sb, e->name);
        if (!e->prefix)
            put(sb, ast_op_symbol(e->op));
        break;
    default:
        put(sb, "...");
    }

    if (e->parenthesized)
        put(sb, ")");
}

void ast_to_string(const Node *expr, char *buf, size_t size)
{
    if (!buf || size == 0)
        return;
    StrBuf sb = { buf, size, 0 };
    buf[0] = '\0';
    print_expr(&sb, expr);
    if (sb.len + 1 >= size && size > 4)
        strcpy(buf + size - 4, "...");
}
