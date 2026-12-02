/*
 * diagnostics.h - Central store for every problem found by the analyzer.
 *
 * All four analysis phases report through this module, so the output
 * format (table or JSON) is decided in one place (report.c).
 */
#ifndef EAT_DIAGNOSTICS_H
#define EAT_DIAGNOSTICS_H

typedef enum {
    CAT_LEXICAL = 0,
    CAT_SYNTAX,
    CAT_SEMANTIC,
    CAT_LOGICAL,
    CAT_COUNT
} DiagCategory;

typedef struct {
    DiagCategory category;
    int line;
    int column;     /* 1-based, 0 when unknown */
    char *message;
    char *hint;     /* optional plain-language advice, may be NULL */
    int seq;        /* insertion order, keeps sorting stable */
} Diagnostic;

void diag_init(void);
void diag_free(void);

/*
 * Report a problem. Returns the index of the new diagnostic, or -1 when it
 * was dropped as a duplicate or as noise caused by an earlier error on the
 * same line (e.g. a syntax error right after an invalid character).
 */
int  diag_report(DiagCategory cat, int line, int column, const char *fmt, ...)
     __attribute__((format(printf, 4, 5)));

/* Attach a hint to a diagnostic returned by diag_report (ignored for -1). */
void diag_hint(int index, const char *fmt, ...)
     __attribute__((format(printf, 2, 3)));

int  diag_count(void);
const Diagnostic *diag_at(int index);
int  diag_count_category(DiagCategory cat);
int  diag_line_has(int line, DiagCategory cat);
int  diag_error_count(void);    /* lexical + syntax + semantic */
int  diag_warning_count(void);  /* logical */
void diag_sort(void);

const char *diag_category_name(DiagCategory cat);
const char *diag_severity_name(DiagCategory cat);

#endif
