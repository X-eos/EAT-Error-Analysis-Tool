/*
 * lexer.l - Lexical analyzer for Mini C (Phase 1).
 *
 * Recognises the tokens of the Mini C subset and reports LEXICAL errors:
 *   - invalid characters / unsupported symbols
 *   - identifiers that start with a digit
 *   - malformed numbers (12.3.4)
 *   - unterminated strings, character constants and comments
 *   - unsupported or malformed preprocessor directives
 *
 * After reporting, the lexer keeps going (and, where possible, still hands
 * a sensible token to the parser) so that one run finds every problem.
 */

%{
#include <ctype.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "parser.tab.h"
#include "diagnostics.h"
#include "lexer_state.h"
#include "syntax.h"
#include "toklog.h"

LexToken lex_prev;
LexToken lex_cur;

static int yycolumn = 1;
static int comment_line;
static int comment_col;

/* open '{' positions, used to recover from a missing '}' at end of file */
#define BRACE_STACK 512
static int brace_line[BRACE_STACK];
static int brace_col[BRACE_STACK];
static int brace_indent[BRACE_STACK];   /* indentation of the line holding '{' */
static int brace_depth;

/*
 * Indentation heuristic: a '}' that starts a line less indented than the
 * line of the '{' it closes probably belongs to an outer block, so the
 * inner block is the one missing its '}'.
 */
static int suspect_line, suspect_col;
static int line_indent = 1;         /* column of the first token on this line */
static int last_token_line;
static int comment_unterminated;

#define YY_USER_ACTION                                  \
    yylloc.first_line = yylloc.last_line = yylineno;    \
    yylloc.first_column = yycolumn;                     \
    yylloc.last_column = yycolumn + (int)yyleng - 1;    \
    yycolumn += (int)yyleng;

static int  token(int code, const char *kind);
static int  token_text(int code, const char *kind);
static int  end_of_input(void);
static void lexical_error(const char *hint, const char *fmt, ...)
            __attribute__((format(printf, 2, 3)));
static void bad_character(void);
%}

%option noyywrap yylineno nounput noinput 8bit
%x COMMENT

D       [0-9]
L       [A-Za-z_]
H       [0-9A-Fa-f]
E       [eE][+-]?{D}+
WS      [ \t\r\f\v]

%%

 /* ---- comments -------------------------------------------------------- */

"/*"                    { comment_line = yylineno; comment_col = yylloc.first_column; BEGIN(COMMENT); }
<COMMENT>"*/"           { BEGIN(INITIAL); }
<COMMENT>[^*\n]+        { }
<COMMENT>"*"            { }
<COMMENT>\n             { yycolumn = 1; }
<COMMENT><<EOF>>        {
                            int i = diag_report(CAT_LEXICAL, comment_line, comment_col,
                                "Unterminated comment: '/*' is never closed with '*/'");
                            diag_hint(i, "Close the comment with '*/'. Everything after '/*' was ignored.");
                            comment_unterminated = 1;
                            BEGIN(INITIAL);
                            return end_of_input();
                        }
"//".*                  { }

 /* ---- preprocessor (only #include is part of Mini C) ------------------- */

^{WS}*"#"{WS}*"include"{WS}*("<"[^>\n]+">"|\"[^"\n]+\"){WS}*("//".*)?  {
                            char *p = yytext;
                            while (*p == ' ' || *p == '\t') p++;
                            toklog_add("PREPROCESSOR", p, yylineno, yylloc.first_column);
                        }
^{WS}*"#"{WS}*"include".*  {
                            int i = diag_report(CAT_LEXICAL, yylineno, yylloc.first_column,
                                "Malformed #include directive");
                            diag_hint(i, "Write it as #include <stdio.h> or #include \"file.h\".");
                        }
^{WS}*"#"{WS}*{L}+.*    {
                            char name[32] = "";
                            sscanf(strchr(yytext, '#') + 1, " %31[A-Za-z_]", name);
                            int i = diag_report(CAT_LEXICAL, yylineno, yylloc.first_column,
                                "Unsupported preprocessor directive '#%s'", name);
                            diag_hint(i, "Mini C only supports #include. Write constants directly in the code.");
                        }

 /* ---- keywords ---------------------------------------------------------- */

"int"                   { return token(TK_INT, "KEYWORD"); }
"float"                 { return token(TK_FLOAT, "KEYWORD"); }
"char"                  { return token(TK_CHAR, "KEYWORD"); }
"void"                  { return token(TK_VOID, "KEYWORD"); }
"if"                    { return token(TK_IF, "KEYWORD"); }
"else"                  { return token(TK_ELSE, "KEYWORD"); }
"while"                 { return token(TK_WHILE, "KEYWORD"); }
"for"                   { return token(TK_FOR, "KEYWORD"); }
"return"                { return token(TK_RETURN, "KEYWORD"); }
"break"                 { return token(TK_BREAK, "KEYWORD"); }
"continue"              { return token(TK_CONTINUE, "KEYWORD"); }
"printf"                { return token(TK_PRINTF, "BUILTIN"); }

"double"|"long"|"short"|"signed"|"unsigned"|"const"|"volatile"|"static"|"extern"|"register"|"auto" {
                            return token_text(TK_UNSUPPORTED_TYPE, "KEYWORD");
                        }
"switch"|"case"|"default"|"do"|"goto"|"struct"|"union"|"enum"|"typedef"|"sizeof" {
                            return token_text(TK_UNSUPPORTED_KW, "KEYWORD");
                        }

 /* ---- numbers ----------------------------------------------------------- */

0[xX]{H}+               { return token_text(TK_INT_LIT, "INT_CONST"); }
{D}+"."{D}+("."{D}+)+   {
                            int i = diag_report(CAT_LEXICAL, yylineno, yylloc.first_column,
                                "Malformed number '%s'", yytext);
                            diag_hint(i, "A number can contain at most one decimal point, e.g. 12.34");
                            return token_text(TK_FLOAT_LIT, "INVALID");
                        }
{D}+{E}[fF]?            { return token_text(TK_FLOAT_LIT, "FLOAT_CONST"); }
{D}+"."{D}*{E}?[fF]?    { return token_text(TK_FLOAT_LIT, "FLOAT_CONST"); }
"."{D}+{E}?[fF]?        { return token_text(TK_FLOAT_LIT, "FLOAT_CONST"); }
{D}+{L}({L}|{D})*       {
                            int i = diag_report(CAT_LEXICAL, yylineno, yylloc.first_column,
                                "Invalid identifier '%s': a name cannot start with a digit", yytext);
                            diag_hint(i, "Start the name with a letter or '_', e.g. count%c or _%s.",
                                      yytext[0], yytext);
                            return token_text(TK_ID, "INVALID");
                        }
{D}+                    { return token_text(TK_INT_LIT, "INT_CONST"); }

 /* ---- identifiers ------------------------------------------------------- */

{L}({L}|{D})*           { return token_text(TK_ID, "IDENTIFIER"); }

 /* ---- string and character constants ------------------------------------ */

\"(\\.|[^"\\\n])*\"     { return token_text(TK_STRING_LIT, "STRING"); }
\"(\\.|[^"\\\n])*       {
                            int i = diag_report(CAT_LEXICAL, yylineno, yylloc.first_column,
                                "Unterminated string literal");
                            diag_hint(i, "Close the string with a double quote (\") on the same line.");
                            return token_text(TK_STRING_LIT, "INVALID");
                        }
\'(\\.|[^'\\\n])\'      { return token_text(TK_CHAR_LIT, "CHAR_CONST"); }
\'\'                    {
                            int i = diag_report(CAT_LEXICAL, yylineno, yylloc.first_column,
                                "Empty character constant ''");
                            diag_hint(i, "A character constant holds exactly one character, e.g. 'a'.");
                            return token_text(TK_CHAR_LIT, "INVALID");
                        }
\'(\\.|[^'\\\n]){2,}\'  {
                            int i = diag_report(CAT_LEXICAL, yylineno, yylloc.first_column,
                                "Invalid character constant %s: it contains more than one character", yytext);
                            diag_hint(i, "Use single quotes for one character ('a') and double quotes for text (\"abc\").");
                            return token_text(TK_CHAR_LIT, "INVALID");
                        }
\'(\\.|[^'\\\n])*       {
                            int i = diag_report(CAT_LEXICAL, yylineno, yylloc.first_column,
                                "Unterminated character constant");
                            diag_hint(i, "Close the character constant with a single quote, e.g. 'a'.");
                            return token_text(TK_CHAR_LIT, "INVALID");
                        }

 /* ---- operators and punctuation ------------------------------------------ */

"+="                    { return token(TK_ADD_ASSIGN, "OPERATOR"); }
"-="                    { return token(TK_SUB_ASSIGN, "OPERATOR"); }
"*="                    { return token(TK_MUL_ASSIGN, "OPERATOR"); }
"/="                    { return token(TK_DIV_ASSIGN, "OPERATOR"); }
"%="                    { return token(TK_MOD_ASSIGN, "OPERATOR"); }
"++"                    { return token(TK_INC, "OPERATOR"); }
"--"                    { return token(TK_DEC, "OPERATOR"); }
"&&"                    { return token(TK_AND, "OPERATOR"); }
"||"                    { return token(TK_OR, "OPERATOR"); }
"=="                    { return token(TK_EQ, "OPERATOR"); }
"!="                    { return token(TK_NE, "OPERATOR"); }
"<="                    { return token(TK_LE, "OPERATOR"); }
">="                    { return token(TK_GE, "OPERATOR"); }
"="                     { return token(TK_ASSIGN, "OPERATOR"); }
"<"                     { return token(TK_LT, "OPERATOR"); }
">"                     { return token(TK_GT, "OPERATOR"); }
"+"                     { return token(TK_PLUS, "OPERATOR"); }
"-"                     { return token(TK_MINUS, "OPERATOR"); }
"*"                     { return token(TK_STAR, "OPERATOR"); }
"/"                     { return token(TK_SLASH, "OPERATOR"); }
"%"                     { return token(TK_PERCENT, "OPERATOR"); }
"!"                     { return token(TK_NOT, "OPERATOR"); }
";"                     { return token(TK_SEMI, "PUNCTUATOR"); }
","                     { return token(TK_COMMA, "PUNCTUATOR"); }
"("                     { return token(TK_LPAREN, "PUNCTUATOR"); }
")"                     { return token(TK_RPAREN, "PUNCTUATOR"); }
"{"                     {
                            int code = token(TK_LBRACE, "PUNCTUATOR");
                            if (brace_depth < BRACE_STACK) {
                                brace_line[brace_depth] = yylineno;
                                brace_col[brace_depth] = yylloc.first_column;
                                brace_indent[brace_depth] = line_indent;
                            }
                            brace_depth++;
                            return code;
                        }
"}"                     {
                            if (brace_depth == 0) {
                                toklog_add("INVALID", yytext, yylineno, yylloc.first_column);
                                syntax_report(yylineno, yylloc.first_column,
                                    "Remove it, or check that every '{' above has exactly one matching '}'.",
                                    "Unmatched '}': there is no open block to close");
                            } else {
                                int code = token(TK_RBRACE, "PUNCTUATOR");
                                brace_depth--;
                                if (brace_depth < BRACE_STACK && !suspect_line &&
                                    line_indent == yylloc.first_column &&
                                    yylloc.first_column < brace_indent[brace_depth]) {
                                    suspect_line = brace_line[brace_depth];
                                    suspect_col = brace_col[brace_depth];
                                }
                                return code;
                            }
                        }

"<<="|">>="|"&="|"|="|"^="|"<<"|">>"|"->" {
                            toklog_add("INVALID", yytext, yylineno, yylloc.first_column);
                            int i = diag_report(CAT_LEXICAL, yylineno, yylloc.first_column,
                                "Operator '%s' is not supported in Mini C", yytext);
                            diag_hint(i, "Mini C supports arithmetic (+ - * / %%), relational and logical (&& || !) operators.");
                        }
"&"|"|"                 {
                            toklog_add("INVALID", yytext, yylineno, yylloc.first_column);
                            int i = diag_report(CAT_LEXICAL, yylineno, yylloc.first_column,
                                "Operator '%s' is not supported in Mini C", yytext);
                            diag_hint(i, "Did you mean the logical operator '%s%s'? Pointers and bitwise operators are outside Mini C.",
                                      yytext, yytext);
                        }
"["|"]"                 {
                            toklog_add("INVALID", yytext, yylineno, yylloc.first_column);
                            int i = diag_report(CAT_LEXICAL, yylineno, yylloc.first_column,
                                "Arrays ('[ ]') are not supported in Mini C");
                            diag_hint(i, "Use separate variables instead of an array.");
                        }

 /* ---- whitespace and everything else ------------------------------------ */

{WS}+                   { }
\n                      { yycolumn = 1; }
[\xC0-\xF7][\x80-\xBF]+ {
                            toklog_add("INVALID", yytext, yylineno, yylloc.first_column);
                            int i = diag_report(CAT_LEXICAL, yylineno, yylloc.first_column,
                                "Invalid character '%s' (non-ASCII)", yytext);
                            diag_hint(i, "C source code may only use ASCII characters outside strings and comments.");
                        }
.                       { bad_character(); }
<<EOF>>                 { return end_of_input(); }

%%

/* Remember the token for error messages and the token view, then return it. */
static int note(int code, const char *kind, int line, int col, const char *text)
{
    if (line != last_token_line) {
        last_token_line = line;
        line_indent = col;
    }
    lex_prev = lex_cur;
    lex_cur.token = code;
    lex_cur.line = line;
    lex_cur.col = col;
    snprintf(lex_cur.text, sizeof lex_cur.text, "%s", text);
    if (code != 0)
        toklog_add(kind, text, line, col);
    return code;
}

static int token(int code, const char *kind)
{
    return note(code, kind, yylineno, yylloc.first_column, yytext);
}

static int token_text(int code, const char *kind)
{
    yylval.str = strdup(yytext);
    return token(code, kind);
}

/*
 * At end of input, close any blocks that are still open with a virtual
 * '}' so the parser can finish the tree; report each one as a syntax error.
 */
static int end_of_input(void)
{
    yylloc.first_line = yylloc.last_line = yylineno;
    yylloc.first_column = yylloc.last_column = yycolumn;

    if (brace_depth > 0) {
        brace_depth--;
        int line = brace_depth < BRACE_STACK ? brace_line[brace_depth] : yylineno;
        int col = brace_depth < BRACE_STACK ? brace_col[brace_depth] : 0;
        if (suspect_line) {
            line = suspect_line;
            col = suspect_col;
            suspect_line = 0;
        }
        /* an unterminated comment swallowed the '}': already reported */
        if (!comment_unterminated)
            syntax_report(line, col,
                "Add a '}' to close this block. Every '{' needs a matching '}'.",
                "Missing '}': the block opened here is never closed");
        lex_prev = lex_cur;
        lex_cur.token = TK_RBRACE;
        lex_cur.line = yylineno;
        lex_cur.col = yycolumn;
        strcpy(lex_cur.text, "}");
        return TK_RBRACE;
    }
    return note(0, "EOF", yylineno, yycolumn, "end of file");
}

static void lexical_error(const char *hint, const char *fmt, ...)
{
    char message[256];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(message, sizeof message, fmt, ap);
    va_end(ap);

    int i = diag_report(CAT_LEXICAL, yylineno, yylloc.first_column, "%s", message);
    if (hint)
        diag_hint(i, "%s", hint);
}

static void bad_character(void)
{
    unsigned char c = (unsigned char)yytext[0];
    char shown[16];

    if (isprint(c))
        snprintf(shown, sizeof shown, "%c", c);
    else
        snprintf(shown, sizeof shown, "\\x%02X", c);
    toklog_add("INVALID", shown, yylineno, yylloc.first_column);

    switch (c) {
    case '#':
        lexical_error("'#' may only start a preprocessor line such as #include <stdio.h>.",
                      "Invalid character '#'");
        break;
    case '.':
        lexical_error("A '.' is only valid inside a number such as 3.14.",
                      "Invalid character '.'");
        break;
    case '?': case ':':
        /* same message for both halves, so `a ? b : c` is reported once */
        lexical_error("Use an if/else statement instead.",
                      "The conditional operator '? :' is not supported in Mini C");
        break;
    case '~': case '^':
        lexical_error("This operator is outside the Mini C subset.",
                      "Operator '%s' is not supported in Mini C", shown);
        break;
    default:
        lexical_error("Remove this character; it is not part of the C language.",
                      "Invalid character '%s'", shown);
    }
}

void lex_reset(FILE *in)
{
    yyin = in;
    yylineno = 1;
    yycolumn = 1;
    brace_depth = 0;
    suspect_line = suspect_col = 0;
    line_indent = 1;
    last_token_line = 0;
    comment_unterminated = 0;
    memset(&lex_prev, 0, sizeof lex_prev);
    memset(&lex_cur, 0, sizeof lex_cur);
    BEGIN(INITIAL);
    yyrestart(in);
}
