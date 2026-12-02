/*
 * symtab.h - Scoped symbol table.
 *
 * Scopes form a stack while the semantic pass runs. Symbols are never
 * freed when a scope closes, so the logical pass and the report can still
 * see every symbol afterwards.
 */
#ifndef EAT_SYMTAB_H
#define EAT_SYMTAB_H

#include "types.h"

typedef enum { SYM_VARIABLE, SYM_FUNCTION } SymbolKind;

typedef struct Symbol {
    char *name;
    SymbolKind kind;
    DataType type;
    int line;
    int col;
    int depth;              /* 0 = global scope */
    char *scope_name;

    /* filled in by the logical pass */
    int assigned;           /* a value has been stored (in text order) */
    int reads;
    int writes;
    int warned_uninit;
} Symbol;

void    symtab_init(void);
void    symtab_free(void);

void    symtab_enter(const char *scope_name);
void    symtab_exit(void);
int     symtab_depth(void);

Symbol *symtab_declare(const char *name, SymbolKind kind, DataType type,
                       int line, int col);
Symbol *symtab_lookup(const char *name);        /* innermost visible */
Symbol *symtab_lookup_local(const char *name);  /* current scope only */

int     symtab_count(void);                     /* all symbols ever declared */
Symbol *symtab_at(int index);

#endif
