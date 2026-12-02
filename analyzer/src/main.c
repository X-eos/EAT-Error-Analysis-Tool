/*
 * main.c - Command-line entry point of the Error Analysis Tool (EAT).
 *
 *   eat [options] [file.c]        (reads standard input without a file)
 *
 * Runs the four phases in order - lexical, syntax, semantic, logical - and
 * prints every problem found. Exit status: 0 = no errors (warnings are
 * allowed), 1 = errors found, 2 = usage or I/O failure.
 */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "analysis.h"
#include "diagnostics.h"
#include "lexer_state.h"
#include "report.h"
#include "symtab.h"
#include "toklog.h"

typedef enum { FORMAT_TABLE, FORMAT_JSON } OutputFormat;

typedef struct {
    OutputFormat format;
    int header;
    int tokens;
    int symbols;
    int summary;
    const char *path;
    const char *name;       /* display name for JSON when reading stdin */
} Options;

static void usage(FILE *out)
{
    fprintf(out,
        "EAT - Error Analysis Tool for Mini C (version %s)\n"
        "\n"
        "Usage: eat [options] [file.c]\n"
        "\n"
        "Reads standard input when no file (or '-') is given.\n"
        "\n"
        "Options:\n"
        "  -f, --format=FMT   output format: table (default) or json\n"
        "  -j, --json         same as --format=json\n"
        "  -t, --tokens       also print the token stream\n"
        "  -s, --symbols      also print the symbol table\n"
        "  -q, --quiet        no header and no summary (table format)\n"
        "      --name=NAME    source name to show in JSON output\n"
        "  -h, --help         show this help\n"
        "  -v, --version      show the version\n",
        EAT_VERSION);
}

static int parse_args(int argc, char **argv, Options *opt)
{
    *opt = (Options){ .format = FORMAT_TABLE, .header = 1, .summary = 1 };

    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!strcmp(a, "-h") || !strcmp(a, "--help")) {
            usage(stdout);
            exit(0);
        } else if (!strcmp(a, "-v") || !strcmp(a, "--version")) {
            printf("eat %s\n", EAT_VERSION);
            exit(0);
        } else if (!strcmp(a, "-j") || !strcmp(a, "--json") || !strcmp(a, "--format=json")) {
            opt->format = FORMAT_JSON;
        } else if (!strcmp(a, "--format=table")) {
            opt->format = FORMAT_TABLE;
        } else if (!strcmp(a, "-f") && i + 1 < argc) {
            const char *f = argv[++i];
            if (!strcmp(f, "json"))
                opt->format = FORMAT_JSON;
            else if (!strcmp(f, "table"))
                opt->format = FORMAT_TABLE;
            else {
                fprintf(stderr, "eat: unknown format '%s'\n", f);
                return 0;
            }
        } else if (!strcmp(a, "-t") || !strcmp(a, "--tokens")) {
            opt->tokens = 1;
        } else if (!strcmp(a, "-s") || !strcmp(a, "--symbols")) {
            opt->symbols = 1;
        } else if (!strcmp(a, "-q") || !strcmp(a, "--quiet")) {
            opt->header = 0;
            opt->summary = 0;
        } else if (!strncmp(a, "--name=", 7)) {
            opt->name = a + 7;
        } else if (a[0] == '-' && a[1] != '\0') {
            fprintf(stderr, "eat: unknown option '%s'\n", a);
            return 0;
        } else if (opt->path) {
            fprintf(stderr, "eat: only one input file can be analyzed at a time\n");
            return 0;
        } else {
            opt->path = a;
        }
    }
    return 1;
}

int main(int argc, char **argv)
{
    Options opt;
    if (!parse_args(argc, argv, &opt)) {
        usage(stderr);
        return 2;
    }

    FILE *in = stdin;
    const char *source_name = opt.name ? opt.name : "<stdin>";
    if (opt.path && strcmp(opt.path, "-") != 0) {
        in = fopen(opt.path, "r");
        if (!in) {
            fprintf(stderr, "eat: cannot open '%s': %s\n", opt.path, strerror(errno));
            return 2;
        }
        if (!opt.name)
            source_name = opt.path;
    }

    diag_init();
    symtab_init();
    lex_reset(in);

    Node *program = parse_program();    /* phases 1 and 2 */
    semantic_analyze(program);          /* phase 3 */
    logical_analyze(program);           /* phase 4 */
    diag_sort();

    if (opt.format == FORMAT_JSON) {
        report_json(stdout, source_name, opt.tokens, opt.symbols);
    } else {
        report_table(stdout, opt.header);
        if (opt.symbols) {
            printf("\nSYMBOL TABLE\n");
            report_symbols(stdout);
        }
        if (opt.tokens) {
            printf("\nTOKENS\n");
            report_tokens(stdout);
        }
        if (opt.summary)
            report_summary(stderr);
    }

    int status = diag_error_count() > 0 ? 1 : 0;

    ast_free(program);
    symtab_free();
    toklog_free();
    diag_free();
    if (in != stdin)
        fclose(in);
    return status;
}
