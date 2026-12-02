/*
 * report.h - Output formats for the analysis results.
 */
#ifndef EAT_REPORT_H
#define EAT_REPORT_H

#include <stdio.h>

#define EAT_VERSION "1.0.0"

void report_table(FILE *out, int with_header);
void report_tokens(FILE *out);
void report_symbols(FILE *out);
void report_summary(FILE *out);
void report_json(FILE *out, const char *source_name, int with_tokens, int with_symbols);

#endif
