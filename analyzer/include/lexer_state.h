/*
 * lexer_state.h - Information the lexer keeps about recent tokens.
 *
 * The syntax-error explainer uses the previous token and the lookahead to
 * turn a raw parser error into a plain-language message.
 */
#ifndef EAT_LEXER_STATE_H
#define EAT_LEXER_STATE_H

#include <stdio.h>

typedef struct {
    int token;      /* parser token code, 0 for end of input */
    int line;
    int col;
    char text[64];
} LexToken;

extern LexToken lex_prev;   /* last token handed to the parser before lex_cur */
extern LexToken lex_cur;    /* most recent token (the parser's lookahead) */

extern FILE *yyin;
int  yylex(void);
void lex_reset(FILE *in);

#endif
