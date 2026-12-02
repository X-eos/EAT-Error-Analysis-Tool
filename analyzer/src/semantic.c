/*
 * semantic.c - Semantic analyzer for Mini C (Phase 3).
 *
 * Walks the AST with a scoped symbol table and reports SEMANTIC errors:
 *   - undeclared variables
 *   - variables declared twice in the same scope
 *   - type mismatches (strings in numeric contexts, % on floats, ...)
 *   - reserved keywords used as variable names
 *   - misplaced break / continue, wrong return values, bad printf calls
 *
 * Every identifier node is linked to its Symbol and every expression gets
 * its type in `dtype`, which the logical phase relies on.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "analysis.h"
#include "diagnostics.h"
#include "symtab.h"

static DataType return_type;
static const char *function_name;
static int loop_depth;

/* names already reported as undeclared, so each is reported only once */
static char **undeclared;
static int undeclared_count;

static DataType check_expr(Node *e);
static void check_stmt(Node *s);

static void check_list(Node *s)
{
    for (; s; s = s->next)
        check_stmt(s);
}

/* ---- name resolution -------------------------------------------------------- */

static int already_reported(const char *name)
{
    for (int i = 0; i < undeclared_count; i++)
        if (strcmp(undeclared[i], name) == 0)
            return 1;
    return 0;
}

static void remember_undeclared(const char *name)
{
    char **grown = realloc(undeclared, (size_t)(undeclared_count + 1) * sizeof *grown);
    if (!grown)
        return;
    undeclared = grown;
    undeclared[undeclared_count++] = strdup(name);
}

static Symbol *resolve(Node *n)
{
    Symbol *s = symtab_lookup(n->name);
    if (s && s->kind == SYM_FUNCTION) {
        int i = diag_report(CAT_SEMANTIC, n->line, n->col,
                            "'%s' is a function, not a variable", n->name);
        diag_hint(i, "Only variables can be used in expressions and assignments.");
        return NULL;
    }
    if (!s && !already_reported(n->name)) {
        remember_undeclared(n->name);
        int i = diag_report(CAT_SEMANTIC, n->line, n->col,
                            "Variable '%s' is not declared", n->name);
        diag_hint(i, "Declare it before using it, e.g. 'int %s;'. Also check the spelling.", n->name);
    }
    n->sym = s;
    return s;
}

/* ---- type rules --------------------------------------------------------------- */

static void check_store(DataType target, DataType value, const char *name, int line, int col)
{
    if (target == TY_UNKNOWN || value == TY_UNKNOWN)
        return;
    if (value == TY_STRING && target != TY_STRING) {
        int i = diag_report(CAT_SEMANTIC, line, col,
                            "Type mismatch: cannot store a string in '%s' variable '%s'",
                            type_name(target), name);
        if (target == TY_CHAR)
            diag_hint(i, "A char holds one character in single quotes, e.g. 'A'. Double quotes make a string.");
        else
            diag_hint(i, "Strings cannot be stored in numeric variables. Use a number instead.");
    }
}

static int is_arithmetic(Op op)
{
    return op == OP_ADD || op == OP_SUB || op == OP_MUL || op == OP_DIV || op == OP_MOD;
}

static Op arithmetic_of(Op assign_op)
{
    switch (assign_op) {
    case OP_ADD_ASSIGN: return OP_ADD;
    case OP_SUB_ASSIGN: return OP_SUB;
    case OP_MUL_ASSIGN: return OP_MUL;
    case OP_DIV_ASSIGN: return OP_DIV;
    case OP_MOD_ASSIGN: return OP_MOD;
    default:            return OP_NONE;
    }
}

/* Type of `left op right`, reporting invalid operand types. */
static DataType binary_type(Op op, DataType l, DataType r, int line, int col)
{
    const char *sym = ast_op_symbol(op);

    if (l == TY_STRING || r == TY_STRING) {
        int i = diag_report(CAT_SEMANTIC, line, col,
                            "Type mismatch: operator '%s' cannot be used with a string", sym);
        diag_hint(i, "Strings can only be printed with printf; they cannot be computed with or compared.");
        return TY_UNKNOWN;
    }
    if (l == TY_VOID || r == TY_VOID) {
        diag_report(CAT_SEMANTIC, line, col, "Type mismatch: operator '%s' used with a void value", sym);
        return TY_UNKNOWN;
    }
    if (op == OP_MOD && (l == TY_FLOAT || r == TY_FLOAT)) {
        int i = diag_report(CAT_SEMANTIC, line, col,
                            "Type mismatch: operator '%%' requires integer operands, not 'float'");
        diag_hint(i, "The remainder operator only works on int or char values.");
        return TY_INT;
    }
    if (!is_arithmetic(op))
        return TY_INT;          /* relational and logical results are int */
    if (l == TY_UNKNOWN || r == TY_UNKNOWN)
        return TY_UNKNOWN;
    return (l == TY_FLOAT || r == TY_FLOAT) ? TY_FLOAT : TY_INT;
}

/* ---- expressions ----------------------------------------------------------------- */

static DataType check_expr(Node *e)
{
    if (!e)
        return TY_UNKNOWN;

    DataType t = TY_UNKNOWN;
    switch (e->kind) {
    case N_INT_LIT:    t = TY_INT; break;
    case N_FLOAT_LIT:  t = TY_FLOAT; break;
    case N_CHAR_LIT:   t = TY_CHAR; break;
    case N_STRING_LIT: t = TY_STRING; break;

    case N_IDENT: {
        Symbol *s = resolve(e);
        t = s ? s->type : TY_UNKNOWN;
        break;
    }

    case N_ASSIGN: {
        DataType value = check_expr(e->a);
        Symbol *s = resolve(e);
        if (!s)
            break;
        t = s->type;
        if (e->op == OP_ASSIGN) {
            check_store(s->type, value, e->name, e->line, e->col);
        } else if (e->a) {
            binary_type(arithmetic_of(e->op), s->type, value, e->line, e->col);
        }
        break;
    }

    case N_BINARY: {
        DataType l = check_expr(e->a);
        DataType r = check_expr(e->b);
        t = binary_type(e->op, l, r, e->line, e->col);
        break;
    }

    case N_UNARY: {
        DataType operand = check_expr(e->a);
        if (operand == TY_STRING) {
            diag_report(CAT_SEMANTIC, e->line, e->col,
                        "Type mismatch: operator '%s' cannot be used with a string",
                        ast_op_symbol(e->op));
            t = TY_UNKNOWN;
        } else if (e->op == OP_NOT) {
            t = TY_INT;
        } else {
            t = operand == TY_CHAR ? TY_INT : operand;
        }
        break;
    }

    case N_INCDEC: {
        Symbol *s = resolve(e);
        t = s ? s->type : TY_UNKNOWN;
        break;
    }

    default:
        break;
    }

    e->dtype = t;
    return t;
}

/* ---- declarations ----------------------------------------------------------------- */

static void declare_variable(Node *var, DataType type)
{
    if (var->keyword_name) {
        int i = diag_report(CAT_SEMANTIC, var->line, var->col,
                            "Keyword '%s' cannot be used as a variable name", var->name);
        diag_hint(i, "'%s' is reserved by C. Choose another name, e.g. '%s_value'.",
                  var->name, var->name);
        check_expr(var->a);
        return;
    }

    if (type == TY_VOID) {
        int i = diag_report(CAT_SEMANTIC, var->line, var->col,
                            "Variable '%s' cannot have type 'void'", var->name);
        diag_hint(i, "Use int, float or char for variables.");
        type = TY_UNKNOWN;
    }

    Symbol *existing = symtab_lookup_local(var->name);
    if (existing) {
        int i = diag_report(CAT_SEMANTIC, var->line, var->col,
                            "Variable '%s' is already declared at line %d",
                            var->name, existing->line);
        diag_hint(i, "Remove the second declaration, or give this variable a different name.");
        var->sym = existing;
    } else {
        var->sym = symtab_declare(var->name, SYM_VARIABLE, type, var->line, var->col);
    }

    /* the name is in scope inside its own initializer, as in C */
    if (var->a) {
        DataType value = check_expr(var->a);
        check_store(var->sym->type, value, var->name, var->a->line, var->a->col);
    }
}

/* ---- statements --------------------------------------------------------------------- */

static void check_printf(Node *s)
{
    Node *format = s->a;
    if (!format) {
        int i = diag_report(CAT_SEMANTIC, s->line, s->col, "printf() needs a format string");
        diag_hint(i, "Example: printf(\"%%d\\n\", x);");
        return;
    }
    if (format->kind != N_STRING_LIT) {
        int i = diag_report(CAT_SEMANTIC, format->line, format->col,
                            "The first argument of printf must be a format string");
        diag_hint(i, "Example: printf(\"%%d\\n\", x); instead of printf(x);");
    }
    for (Node *arg = format; arg; arg = arg->next)
        check_expr(arg);
}

static void check_function(Node *f)
{
    if (symtab_lookup_local(f->name)) {
        diag_report(CAT_SEMANTIC, f->line, f->col,
                    "'%s' is already declared in this scope", f->name);
    } else {
        f->sym = symtab_declare(f->name, SYM_FUNCTION, f->dtype, f->line, f->col);
    }

    DataType saved_type = return_type;
    const char *saved_name = function_name;
    return_type = f->dtype;
    function_name = f->name;

    symtab_enter(f->name);
    if (f->a)
        check_list(f->a->a);    /* the body shares the function scope */
    symtab_exit();

    return_type = saved_type;
    function_name = saved_name;
}

static void check_return(Node *s)
{
    DataType value = check_expr(s->a);
    if (!function_name)
        return;

    if (return_type == TY_VOID && s->a) {
        int i = diag_report(CAT_SEMANTIC, s->line, s->col,
                            "Function '%s' is void but returns a value", function_name);
        diag_hint(i, "Remove the value: write 'return;'.");
    } else if (value == TY_STRING && return_type != TY_STRING) {
        int i = diag_report(CAT_SEMANTIC, s->line, s->col,
                            "Type mismatch: function '%s' must return '%s', not a string",
                            function_name, type_name(return_type));
        diag_hint(i, "Return a number, e.g. 'return 0;'.");
    }
}

static void check_stmt(Node *s)
{
    if (!s)
        return;

    switch (s->kind) {
    case N_FUNC:
        check_function(s);
        break;

    case N_BLOCK: {
        char name[32];
        snprintf(name, sizeof name, "block@%d", s->line);
        symtab_enter(name);
        check_list(s->a);
        symtab_exit();
        break;
    }

    case N_DECL:
        for (Node *v = s->a; v; v = v->next)
            declare_variable(v, s->dtype);
        break;

    case N_EXPR_STMT:
        check_expr(s->a);
        break;

    case N_IF:
        check_expr(s->a);
        check_stmt(s->b);
        check_stmt(s->c);
        break;

    case N_WHILE:
        check_expr(s->a);
        loop_depth++;
        check_stmt(s->b);
        loop_depth--;
        break;

    case N_FOR: {
        char name[32];
        snprintf(name, sizeof name, "for@%d", s->line);
        symtab_enter(name);
        check_stmt(s->a);
        check_expr(s->b);
        check_expr(s->c);
        loop_depth++;
        check_stmt(s->d);
        loop_depth--;
        symtab_exit();
        break;
    }

    case N_RETURN:
        check_return(s);
        break;

    case N_BREAK:
    case N_CONTINUE:
        if (loop_depth == 0) {
            const char *kw = s->kind == N_BREAK ? "break" : "continue";
            int i = diag_report(CAT_SEMANTIC, s->line, s->col,
                                "'%s' used outside of a loop", kw);
            diag_hint(i, "'%s' is only allowed inside a while or for loop.", kw);
        }
        break;

    case N_PRINTF:
        check_printf(s);
        break;

    default:
        break;
    }
}

void semantic_analyze(Node *program)
{
    return_type = TY_INT;
    function_name = NULL;
    loop_depth = 0;

    symtab_enter("global");
    if (program)
        check_list(program->a);
    symtab_exit();

    for (int i = 0; i < undeclared_count; i++)
        free(undeclared[i]);
    free(undeclared);
    undeclared = NULL;
    undeclared_count = 0;
}
