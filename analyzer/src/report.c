/*
 * report.c - Prints the analysis results.
 *
 * Table format (default, from the project proposal):
 *
 *     TYPE      | LINE | MESSAGE
 *     LEXICAL   |    3 | Invalid character '@'
 *
 * JSON format (used by the GUI) adds columns, hints, symbols and tokens.
 */
#include "report.h"

#include "diagnostics.h"
#include "symtab.h"
#include "toklog.h"

/* ---- table ------------------------------------------------------------------ */

void report_table(FILE *out, int with_header)
{
    if (with_header)
        fprintf(out, "%-10s| %4s | %s\n", "TYPE", "LINE", "MESSAGE");
    for (int i = 0; i < diag_count(); i++) {
        const Diagnostic *d = diag_at(i);
        fprintf(out, "%-10s| %4d | %s\n", diag_category_name(d->category), d->line, d->message);
    }
}

void report_tokens(FILE *out)
{
    fprintf(out, "%5s | %4s | %3s | %-13s | %s\n", "#", "LINE", "COL", "KIND", "LEXEME");
    for (int i = 0; i < toklog_count(); i++) {
        const LoggedToken *t = toklog_at(i);
        fprintf(out, "%5d | %4d | %3d | %-13s | %s\n", i + 1, t->line, t->col, t->kind, t->lexeme);
    }
}

void report_symbols(FILE *out)
{
    fprintf(out, "%-16s | %-8s | %-6s | %-14s | %4s | %5s | %6s\n",
            "NAME", "KIND", "TYPE", "SCOPE", "LINE", "READS", "WRITES");
    for (int i = 0; i < symtab_count(); i++) {
        const Symbol *s = symtab_at(i);
        fprintf(out, "%-16s | %-8s | %-6s | %-14s | %4d | %5d | %6d\n",
                s->name, s->kind == SYM_FUNCTION ? "function" : "variable",
                type_name(s->type), s->scope_name, s->line, s->reads, s->writes);
    }
}

void report_summary(FILE *out)
{
    int errors = diag_error_count();
    int warnings = diag_warning_count();
    fprintf(out, "%d error%s, %d warning%s (lexical %d, syntax %d, semantic %d, logical %d)\n",
            errors, errors == 1 ? "" : "s", warnings, warnings == 1 ? "" : "s",
            diag_count_category(CAT_LEXICAL), diag_count_category(CAT_SYNTAX),
            diag_count_category(CAT_SEMANTIC), diag_count_category(CAT_LOGICAL));
}

/* ---- JSON ------------------------------------------------------------------- */

static void json_string(FILE *out, const char *s)
{
    fputc('"', out);
    for (const unsigned char *p = (const unsigned char *)(s ? s : ""); *p; p++) {
        switch (*p) {
        case '"':  fputs("\\\"", out); break;
        case '\\': fputs("\\\\", out); break;
        case '\n': fputs("\\n", out); break;
        case '\r': fputs("\\r", out); break;
        case '\t': fputs("\\t", out); break;
        default:
            if (*p < 0x20)
                fprintf(out, "\\u%04x", *p);
            else
                fputc(*p, out);
        }
    }
    fputc('"', out);
}

void report_json(FILE *out, const char *source_name, int with_tokens, int with_symbols)
{
    fprintf(out, "{\n  \"tool\": \"EAT\",\n  \"version\": \"%s\",\n  \"source\": ", EAT_VERSION);
    json_string(out, source_name);

    fprintf(out, ",\n  \"summary\": {\"lexical\": %d, \"syntax\": %d, \"semantic\": %d, "
                 "\"logical\": %d, \"errors\": %d, \"warnings\": %d}",
            diag_count_category(CAT_LEXICAL), diag_count_category(CAT_SYNTAX),
            diag_count_category(CAT_SEMANTIC), diag_count_category(CAT_LOGICAL),
            diag_error_count(), diag_warning_count());

    fputs(",\n  \"diagnostics\": [", out);
    for (int i = 0; i < diag_count(); i++) {
        const Diagnostic *d = diag_at(i);
        fprintf(out, "%s\n    {\"type\": \"%s\", \"severity\": \"%s\", \"line\": %d, \"column\": %d, \"message\": ",
                i ? "," : "", diag_category_name(d->category), diag_severity_name(d->category),
                d->line, d->column);
        json_string(out, d->message);
        fputs(", \"hint\": ", out);
        json_string(out, d->hint);
        fputc('}', out);
    }
    fputs(diag_count() ? "\n  ]" : "]", out);

    if (with_symbols) {
        fputs(",\n  \"symbols\": [", out);
        for (int i = 0; i < symtab_count(); i++) {
            const Symbol *s = symtab_at(i);
            fprintf(out, "%s\n    {\"name\": ", i ? "," : "");
            json_string(out, s->name);
            fprintf(out, ", \"kind\": \"%s\", \"type\": \"%s\", \"scope\": ",
                    s->kind == SYM_FUNCTION ? "function" : "variable", type_name(s->type));
            json_string(out, s->scope_name);
            fprintf(out, ", \"depth\": %d, \"line\": %d, \"column\": %d, \"reads\": %d, \"writes\": %d}",
                    s->depth, s->line, s->col, s->reads, s->writes);
        }
        fputs(symtab_count() ? "\n  ]" : "]", out);
    }

    if (with_tokens) {
        fputs(",\n  \"tokens\": [", out);
        for (int i = 0; i < toklog_count(); i++) {
            const LoggedToken *t = toklog_at(i);
            fprintf(out, "%s\n    {\"line\": %d, \"column\": %d, \"kind\": \"%s\", \"lexeme\": ",
                    i ? "," : "", t->line, t->col, t->kind);
            json_string(out, t->lexeme);
            fputc('}', out);
        }
        fputs(toklog_count() ? "\n  ]" : "]", out);
    }

    fputs("\n}\n", out);
}
