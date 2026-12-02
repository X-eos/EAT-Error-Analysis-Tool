/*
 * diagnostics.c - Collects, filters and sorts every reported problem.
 */
#include "diagnostics.h"

#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static Diagnostic *items;
static int count;
static int capacity;
static int next_seq;

static const char *CATEGORY_NAMES[CAT_COUNT] = {
    "LEXICAL", "SYNTAX", "SEMANTIC", "LOGICAL"
};

static char *vformat(const char *fmt, va_list ap)
{
    va_list copy;
    va_copy(copy, ap);
    int len = vsnprintf(NULL, 0, fmt, copy);
    va_end(copy);
    if (len < 0)
        len = 0;

    char *buf = malloc((size_t)len + 1);
    if (!buf) {
        perror("eat");
        exit(2);
    }
    vsnprintf(buf, (size_t)len + 1, fmt, ap);
    return buf;
}

static int position_has(int line, int column, DiagCategory cat)
{
    for (int i = 0; i < count; i++)
        if (items[i].line == line && items[i].column == column && items[i].category == cat)
            return 1;
    return 0;
}

/*
 * One root cause often produces follow-up errors on the same line. Keep
 * the first, most relevant one:
 *   - a syntax error on a line that already has a lexical or syntax error
 *   - a logical warning on a line that is already broken
 *   - a semantic error at the exact spot of a syntax error
 *     (e.g. "strlen is not declared" after "function calls are not supported")
 */
static int is_noise(DiagCategory cat, int line, int column)
{
    switch (cat) {
    case CAT_SYNTAX:
    case CAT_LOGICAL:
        return diag_line_has(line, CAT_LEXICAL) || diag_line_has(line, CAT_SYNTAX);
    case CAT_SEMANTIC:
        return column > 0 && position_has(line, column, CAT_SYNTAX);
    default:
        return 0;
    }
}

void diag_init(void)
{
    diag_free();
}

void diag_free(void)
{
    for (int i = 0; i < count; i++) {
        free(items[i].message);
        free(items[i].hint);
    }
    free(items);
    items = NULL;
    count = capacity = next_seq = 0;
}

int diag_report(DiagCategory cat, int line, int column, const char *fmt, ...)
{
    if (is_noise(cat, line, column))
        return -1;

    va_list ap;
    va_start(ap, fmt);
    char *message = vformat(fmt, ap);
    va_end(ap);

    for (int i = 0; i < count; i++) {
        if (items[i].category == cat && items[i].line == line &&
            strcmp(items[i].message, message) == 0) {
            free(message);
            return -1;
        }
    }

    if (count == capacity) {
        capacity = capacity ? capacity * 2 : 32;
        items = realloc(items, (size_t)capacity * sizeof *items);
        if (!items) {
            perror("eat");
            exit(2);
        }
    }

    items[count] = (Diagnostic){
        .category = cat,
        .line = line,
        .column = column,
        .message = message,
        .hint = NULL,
        .seq = next_seq++,
    };
    return count++;
}

void diag_hint(int index, const char *fmt, ...)
{
    if (index < 0 || index >= count)
        return;

    va_list ap;
    va_start(ap, fmt);
    free(items[index].hint);
    items[index].hint = vformat(fmt, ap);
    va_end(ap);
}

int diag_count(void)
{
    return count;
}

const Diagnostic *diag_at(int index)
{
    return (index >= 0 && index < count) ? &items[index] : NULL;
}

int diag_count_category(DiagCategory cat)
{
    int n = 0;
    for (int i = 0; i < count; i++)
        if (items[i].category == cat)
            n++;
    return n;
}

int diag_line_has(int line, DiagCategory cat)
{
    for (int i = 0; i < count; i++)
        if (items[i].line == line && items[i].category == cat)
            return 1;
    return 0;
}

int diag_error_count(void)
{
    return count - diag_warning_count();
}

int diag_warning_count(void)
{
    return diag_count_category(CAT_LOGICAL);
}

static int compare(const void *pa, const void *pb)
{
    const Diagnostic *a = pa, *b = pb;
    if (a->line != b->line)
        return a->line - b->line;
    if (a->category != b->category)
        return (int)a->category - (int)b->category;
    return a->seq - b->seq;
}

void diag_sort(void)
{
    if (count > 1)
        qsort(items, (size_t)count, sizeof *items, compare);
}

const char *diag_category_name(DiagCategory cat)
{
    return (cat >= 0 && cat < CAT_COUNT) ? CATEGORY_NAMES[cat] : "UNKNOWN";
}

const char *diag_severity_name(DiagCategory cat)
{
    return cat == CAT_LOGICAL ? "warning" : "error";
}
