/*
 * symtab.c - Scoped symbol table.
 */
#include "symtab.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX_DEPTH 128

typedef struct {
    char *name;
    int first_symbol;   /* index into `all` where this scope begins */
} Scope;

static Symbol **all;        /* every symbol, in declaration order */
static int count;
static int capacity;

static Scope scopes[MAX_DEPTH];
static int depth = -1;      /* index of the innermost open scope */

/* Symbols of closed scopes stay in `all`; `visible` marks the live ones. */
static unsigned char *visible;

static void *xrealloc(void *p, size_t n)
{
    p = realloc(p, n);
    if (!p) {
        perror("eat");
        exit(2);
    }
    return p;
}

void symtab_init(void)
{
    symtab_free();
}

void symtab_free(void)
{
    for (int i = 0; i < count; i++) {
        free(all[i]->name);
        free(all[i]->scope_name);
        free(all[i]);
    }
    free(all);
    free(visible);
    all = NULL;
    visible = NULL;
    count = capacity = 0;
    while (depth >= 0)
        free(scopes[depth--].name);
}

void symtab_enter(const char *scope_name)
{
    if (depth + 1 >= MAX_DEPTH) {
        depth++;    /* keep enter/exit balanced, but stop tracking */
        return;
    }
    depth++;
    scopes[depth].name = strdup(scope_name);
    scopes[depth].first_symbol = count;
}

void symtab_exit(void)
{
    if (depth < 0)
        return;
    if (depth < MAX_DEPTH) {
        for (int i = scopes[depth].first_symbol; i < count; i++)
            visible[i] = 0;
        free(scopes[depth].name);
    }
    depth--;
}

int symtab_depth(void)
{
    return depth;
}

Symbol *symtab_declare(const char *name, SymbolKind kind, DataType type,
                       int line, int col)
{
    if (count == capacity) {
        capacity = capacity ? capacity * 2 : 64;
        all = xrealloc(all, (size_t)capacity * sizeof *all);
        visible = xrealloc(visible, (size_t)capacity);
    }

    Symbol *s = calloc(1, sizeof *s);
    if (!s) {
        perror("eat");
        exit(2);
    }
    int d = depth < 0 ? 0 : depth;
    if (d >= MAX_DEPTH)
        d = MAX_DEPTH - 1;

    s->name = strdup(name);
    s->kind = kind;
    s->type = type;
    s->line = line;
    s->col = col;
    s->depth = d;
    s->scope_name = strdup(depth >= 0 ? scopes[d].name : "global");

    all[count] = s;
    visible[count] = 1;
    count++;
    return s;
}

Symbol *symtab_lookup(const char *name)
{
    for (int i = count - 1; i >= 0; i--)
        if (visible[i] && strcmp(all[i]->name, name) == 0)
            return all[i];
    return NULL;
}

Symbol *symtab_lookup_local(const char *name)
{
    if (depth < 0 || depth >= MAX_DEPTH)
        return NULL;
    for (int i = count - 1; i >= scopes[depth].first_symbol; i--)
        if (visible[i] && strcmp(all[i]->name, name) == 0)
            return all[i];
    return NULL;
}

int symtab_count(void)
{
    return count;
}

Symbol *symtab_at(int index)
{
    return (index >= 0 && index < count) ? all[index] : NULL;
}
