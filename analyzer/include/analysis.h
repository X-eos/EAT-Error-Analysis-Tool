/*
 * analysis.h - Entry points of the analysis phases that run on the AST.
 */
#ifndef EAT_ANALYSIS_H
#define EAT_ANALYSIS_H

#include "ast.h"

/* Phase 1+2: lexical and syntax analysis. Returns the (possibly partial) AST. */
Node *parse_program(void);

/* Phase 3: symbol table, declarations and type checks. */
void semantic_analyze(Node *program);

/* Phase 4: warnings about suspicious but legal code. */
void logical_analyze(Node *program);

#endif
