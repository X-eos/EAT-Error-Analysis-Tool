/*
 * toklog.h - Records every token the lexer produces, for the token view.
 */
#ifndef EAT_TOKLOG_H
#define EAT_TOKLOG_H

typedef struct {
    int line;
    int col;
    const char *kind;   /* static string such as "KEYWORD" */
    char *lexeme;
} LoggedToken;

void toklog_add(const char *kind, const char *lexeme, int line, int col);
int  toklog_count(void);
const LoggedToken *toklog_at(int index);
void toklog_free(void);

#endif
