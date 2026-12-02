/*
 * toklog.c - Token stream recorder.
 */
#include "toklog.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static LoggedToken *tokens;
static int count;
static int capacity;

void toklog_add(const char *kind, const char *lexeme, int line, int col)
{
    if (count == capacity) {
        capacity = capacity ? capacity * 2 : 256;
        tokens = realloc(tokens, (size_t)capacity * sizeof *tokens);
        if (!tokens) {
            perror("eat");
            exit(2);
        }
    }
    tokens[count].line = line;
    tokens[count].col = col;
    tokens[count].kind = kind;
    tokens[count].lexeme = strdup(lexeme);
    count++;
}

int toklog_count(void)
{
    return count;
}

const LoggedToken *toklog_at(int index)
{
    return (index >= 0 && index < count) ? &tokens[index] : NULL;
}

void toklog_free(void)
{
    for (int i = 0; i < count; i++)
        free(tokens[i].lexeme);
    free(tokens);
    tokens = NULL;
    count = capacity = 0;
}
