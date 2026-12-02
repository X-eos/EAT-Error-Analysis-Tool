/*
 * syntax.h - Turns parser errors into beginner-friendly messages.
 */
#ifndef EAT_SYNTAX_H
#define EAT_SYNTAX_H

/* What the parser expected when it hit an error (filled in parser.y). */
typedef struct {
    int expects_semi;
    int expects_rparen;
    int expects_lparen;
    int expects_operand;
    int expects_name;
} SyntaxExpectation;

/* Explain the error at the current lookahead token (see lexer_state.h). */
void syntax_explain(const SyntaxExpectation *exp);

/* Report a syntax error found directly by a grammar rule. */
void syntax_report(int line, int col, const char *hint, const char *fmt, ...)
     __attribute__((format(printf, 4, 5)));

/* Number of errors explained so far (used as a runaway guard). */
int syntax_error_count(void);

#endif
