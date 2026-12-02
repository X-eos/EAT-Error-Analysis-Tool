/*
 * parser.y - Syntax analyzer for Mini C (Phase 2).
 *
 * Checks the grammar, builds the AST used by the semantic and logical
 * phases, and recovers from errors with Bison's `error` token so that all
 * problems are reported in one run. Recovery points are:
 *   - end_stmt : error        a missing ';' (statement is kept)
 *   - x = error               an incomplete expression
 *   - stmt : error ';'        skip to the next statement
 *   - stmt : error { ... }    skip to the next block
 *   - { ... error }           skip to the end of the block
 */

%code requires {
#include "ast.h"
}

%code {
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "analysis.h"
#include "diagnostics.h"
#include "lexer_state.h"
#include "syntax.h"

static Node *program_units;

void yyerror(const char *message);

#define MAX_SYNTAX_ERRORS 500

static Node *node_at(NodeKind kind, YYLTYPE loc)
{
    return ast_new(kind, loc.first_line, loc.first_column);
}

static Node *make_block(Node *stmts, YYLTYPE loc)
{
    Node *n = node_at(N_BLOCK, loc);
    n->a = stmts;
    return n;
}

static Node *make_binary(Op op, Node *left, Node *right, YYLTYPE loc)
{
    Node *n = node_at(N_BINARY, loc);
    n->op = op;
    n->a = left;
    n->b = right;
    return n;
}

static Node *make_unary(Op op, Node *operand, YYLTYPE loc)
{
    Node *n = node_at(N_UNARY, loc);
    n->op = op;
    n->a = operand;
    return n;
}

static Node *make_incdec(Op op, char *name, int prefix, YYLTYPE loc)
{
    Node *n = node_at(N_INCDEC, loc);
    n->op = op;
    n->name = name;
    n->prefix = prefix;
    return n;
}

static Node *make_assign(char *name, Op op, Node *value, YYLTYPE loc)
{
    Node *n = node_at(N_ASSIGN, loc);
    n->name = name;
    n->op = op;
    n->a = value;
    return n;
}

static void unsupported_type(const char *word, YYLTYPE loc)
{
    syntax_report(loc.first_line, loc.first_column,
                  "Mini C supports only the types int, float and char.",
                  "Type '%s' is not supported in Mini C", word);
}
}

%define api.token.prefix {TK_}
%define parse.error custom
%locations

%union {
    char *str;
    Node *node;
    int   type;     /* DataType */
    int   op;       /* Op */
}

%token <str> ID             "identifier"
%token <str> INT_LIT        "integer constant"
%token <str> FLOAT_LIT      "float constant"
%token <str> CHAR_LIT       "character constant"
%token <str> STRING_LIT     "string literal"
%token <str> UNSUPPORTED_KW "unsupported keyword"
%token <str> UNSUPPORTED_TYPE "unsupported type"

%token INT "int" FLOAT "float" CHAR "char" VOID "void"
%token IF "if" ELSE "else" WHILE "while" FOR "for"
%token RETURN "return" BREAK "break" CONTINUE "continue" PRINTF "printf"

%token SEMI ";" COMMA "," LPAREN "(" RPAREN ")" LBRACE "{" RBRACE "}"
%token ASSIGN "=" ADD_ASSIGN "+=" SUB_ASSIGN "-=" MUL_ASSIGN "*="
%token DIV_ASSIGN "/=" MOD_ASSIGN "%="
%token OR "||" AND "&&" EQ "==" NE "!=" LT "<" GT ">" LE "<=" GE ">="
%token PLUS "+" MINUS "-" STAR "*" SLASH "/" PERCENT "%" NOT "!"
%token INC "++" DEC "--"

%precedence LOWER_THAN_ELSE
%precedence ELSE

%type <node> unit func_def compound_stmt stmt_list stmt
%type <node> decl_stmt init_list init_decl decl_name
%type <node> expr_stmt if_stmt if_head while_stmt while_head for_stmt for_init opt_expr
%type <node> return_stmt jump_stmt printf_stmt arg_list
%type <node> expr assign_expr or_expr and_expr eq_expr rel_expr add_expr mul_expr
%type <node> unary_expr postfix_expr primary
%type <type> type_spec
%type <op>   assign_op
%type <str>  reserved_word

%destructor { free($$); } <str>
%destructor { ast_free($$); } <node>

%start program

%%

/* ---- program structure -------------------------------------------------- */

program
    : %empty
    | program unit                  { program_units = ast_append(program_units, $2); }
    ;

unit
    : func_def
    | stmt
    ;

func_def
    : type_spec ID LPAREN param_list RPAREN compound_stmt
        {
            $$ = node_at(N_FUNC, @2);
            $$->name = $2;
            $$->dtype = $1;
            $$->a = $6;
        }
    ;

param_list
    : %empty
    | VOID
    ;

type_spec
    : INT                           { $$ = TY_INT; }
    | FLOAT                         { $$ = TY_FLOAT; }
    | CHAR                          { $$ = TY_CHAR; }
    | VOID                          { $$ = TY_VOID; }
    | UNSUPPORTED_TYPE              {
                                        unsupported_type($1, @1);
                                        $$ = strcmp($1, "double") == 0 ? TY_FLOAT : TY_INT;
                                        free($1);
                                    }
    | UNSUPPORTED_TYPE type_spec    { unsupported_type($1, @1); free($1); $$ = $2; }
    ;

compound_stmt
    : LBRACE stmt_list RBRACE       { $$ = make_block($2, @1); }
    | LBRACE stmt_list error RBRACE { yyerrok; $$ = make_block($2, @1); }
    ;

stmt_list
    : %empty                        { $$ = NULL; }
    | stmt_list stmt                { $$ = ast_append($1, $2); }
    ;

/* ---- statements ------------------------------------------------------------ */

stmt
    : compound_stmt
    | decl_stmt
    | expr_stmt
    | if_stmt
    | while_stmt
    | for_stmt
    | return_stmt
    | jump_stmt
    | printf_stmt
    | SEMI                          { $$ = node_at(N_EMPTY, @1); }
    | error SEMI                    { yyerrok; $$ = NULL; }
    | error compound_stmt           { yyerrok; $$ = $2; }
    ;

end_stmt
    : SEMI
    | error                         { yyerrok; }
    ;

decl_stmt
    : type_spec init_list end_stmt
        {
            $$ = node_at(N_DECL, @1);
            $$->dtype = $1;
            $$->a = $2;
        }
    ;

init_list
    : init_decl
    | init_list COMMA init_decl     { $$ = ast_append($1, $3); }
    ;

init_decl
    : decl_name
    | decl_name ASSIGN expr         { $$ = $1; $$->a = $3; }
    | decl_name ASSIGN error        { yyerrok; $$ = $1; }
    ;

decl_name
    : ID                            { $$ = node_at(N_VAR, @1); $$->name = $1; }
    | reserved_word                 { $$ = node_at(N_VAR, @1); $$->name = $1; $$->keyword_name = 1; }
    ;

reserved_word
    : IF                            { $$ = strdup("if"); }
    | ELSE                          { $$ = strdup("else"); }
    | WHILE                         { $$ = strdup("while"); }
    | FOR                           { $$ = strdup("for"); }
    | RETURN                        { $$ = strdup("return"); }
    | BREAK                         { $$ = strdup("break"); }
    | CONTINUE                      { $$ = strdup("continue"); }
    | UNSUPPORTED_KW
    ;

expr_stmt
    : expr end_stmt                 { $$ = node_at(N_EXPR_STMT, @1); $$->a = $1; }
    ;

if_stmt
    : if_head stmt %prec LOWER_THAN_ELSE
        {
            $$ = node_at(N_IF, @1);
            $$->a = $1;
            $$->b = $2;
        }
    | if_head stmt ELSE stmt
        {
            $$ = node_at(N_IF, @1);
            $$->a = $1;
            $$->b = $2;
            $$->c = $4;
        }
    ;

if_head
    : IF LPAREN expr RPAREN         { $$ = $3; }
    | IF LPAREN RPAREN              {
                                        syntax_report(@3.first_line, @3.first_column,
                                            "Write a condition inside the parentheses, e.g. if (x > 0).",
                                            "Missing condition in 'if' statement");
                                        $$ = NULL;
                                    }
    | IF LPAREN expr error          { yyerrok; $$ = $3; }
    | IF error                      { yyerrok; $$ = NULL; }
    ;

while_stmt
    : while_head stmt
        {
            $$ = node_at(N_WHILE, @1);
            $$->a = $1;
            $$->b = $2;
        }
    ;

while_head
    : WHILE LPAREN expr RPAREN      { $$ = $3; }
    | WHILE LPAREN RPAREN           {
                                        syntax_report(@3.first_line, @3.first_column,
                                            "Write a condition inside the parentheses, e.g. while (i < 10).",
                                            "Missing condition in 'while' loop");
                                        $$ = NULL;
                                    }
    | WHILE LPAREN expr error       { yyerrok; $$ = $3; }
    | WHILE error                   { yyerrok; $$ = NULL; }
    ;

for_stmt
    : FOR LPAREN for_init SEMI opt_expr SEMI opt_expr RPAREN stmt
        {
            $$ = node_at(N_FOR, @1);
            $$->a = $3;
            $$->b = $5;
            $$->c = $7;
            $$->d = $9;
        }
    | FOR error                     { yyerrok; $$ = NULL; }
    ;

for_init
    : %empty                        { $$ = NULL; }
    | expr                          { $$ = node_at(N_EXPR_STMT, @1); $$->a = $1; }
    | type_spec init_list
        {
            $$ = node_at(N_DECL, @1);
            $$->dtype = $1;
            $$->a = $2;
        }
    ;

opt_expr
    : %empty                        { $$ = NULL; }
    | expr
    ;

return_stmt
    : RETURN end_stmt               { $$ = node_at(N_RETURN, @1); }
    | RETURN expr end_stmt          { $$ = node_at(N_RETURN, @1); $$->a = $2; }
    ;

jump_stmt
    : BREAK end_stmt                { $$ = node_at(N_BREAK, @1); }
    | CONTINUE end_stmt             { $$ = node_at(N_CONTINUE, @1); }
    ;

printf_stmt
    : PRINTF LPAREN arg_list RPAREN end_stmt
                                    { $$ = node_at(N_PRINTF, @1); $$->a = $3; }
    | PRINTF LPAREN RPAREN end_stmt { $$ = node_at(N_PRINTF, @1); }
    | PRINTF LPAREN arg_list error  { yyerrok; $$ = node_at(N_PRINTF, @1); $$->a = $3; }
    | PRINTF error                  { yyerrok; $$ = NULL; }
    ;

arg_list
    : expr
    | arg_list COMMA expr           { $$ = ast_append($1, $3); }
    ;

/* ---- expressions (lowest to highest precedence) ------------------------------ */

expr
    : assign_expr
    ;

assign_expr
    : or_expr
    | ID assign_op assign_expr      { $$ = make_assign($1, (Op)$2, $3, @1); }
    | ID assign_op error            { yyerrok; $$ = make_assign($1, (Op)$2, NULL, @1); }
    ;

assign_op
    : ASSIGN                        { $$ = OP_ASSIGN; }
    | ADD_ASSIGN                    { $$ = OP_ADD_ASSIGN; }
    | SUB_ASSIGN                    { $$ = OP_SUB_ASSIGN; }
    | MUL_ASSIGN                    { $$ = OP_MUL_ASSIGN; }
    | DIV_ASSIGN                    { $$ = OP_DIV_ASSIGN; }
    | MOD_ASSIGN                    { $$ = OP_MOD_ASSIGN; }
    ;

or_expr
    : and_expr
    | or_expr OR and_expr           { $$ = make_binary(OP_OR, $1, $3, @2); }
    ;

and_expr
    : eq_expr
    | and_expr AND eq_expr          { $$ = make_binary(OP_AND, $1, $3, @2); }
    ;

eq_expr
    : rel_expr
    | eq_expr EQ rel_expr           { $$ = make_binary(OP_EQ, $1, $3, @2); }
    | eq_expr NE rel_expr           { $$ = make_binary(OP_NE, $1, $3, @2); }
    ;

rel_expr
    : add_expr
    | rel_expr LT add_expr          { $$ = make_binary(OP_LT, $1, $3, @2); }
    | rel_expr GT add_expr          { $$ = make_binary(OP_GT, $1, $3, @2); }
    | rel_expr LE add_expr          { $$ = make_binary(OP_LE, $1, $3, @2); }
    | rel_expr GE add_expr          { $$ = make_binary(OP_GE, $1, $3, @2); }
    ;

add_expr
    : mul_expr
    | add_expr PLUS mul_expr        { $$ = make_binary(OP_ADD, $1, $3, @2); }
    | add_expr MINUS mul_expr       { $$ = make_binary(OP_SUB, $1, $3, @2); }
    ;

mul_expr
    : unary_expr
    | mul_expr STAR unary_expr      { $$ = make_binary(OP_MUL, $1, $3, @2); }
    | mul_expr SLASH unary_expr     { $$ = make_binary(OP_DIV, $1, $3, @2); }
    | mul_expr PERCENT unary_expr   { $$ = make_binary(OP_MOD, $1, $3, @2); }
    ;

unary_expr
    : postfix_expr
    | MINUS unary_expr              { $$ = make_unary(OP_NEG, $2, @1); }
    | PLUS unary_expr               { $$ = make_unary(OP_POS, $2, @1); }
    | NOT unary_expr                { $$ = make_unary(OP_NOT, $2, @1); }
    | INC ID                        { $$ = make_incdec(OP_INC, $2, 1, @1); }
    | DEC ID                        { $$ = make_incdec(OP_DEC, $2, 1, @1); }
    ;

postfix_expr
    : primary
    | ID INC                        { $$ = make_incdec(OP_INC, $1, 0, @1); }
    | ID DEC                        { $$ = make_incdec(OP_DEC, $1, 0, @1); }
    ;

primary
    : ID                            { $$ = node_at(N_IDENT, @1); $$->name = $1; }
    | INT_LIT                       { $$ = ast_int_lit($1, @1.first_line, @1.first_column); }
    | FLOAT_LIT                     { $$ = ast_float_lit($1, @1.first_line, @1.first_column); }
    | CHAR_LIT                      { $$ = ast_char_lit($1, @1.first_line, @1.first_column); }
    | STRING_LIT                    { $$ = ast_string_lit($1, @1.first_line, @1.first_column); }
    | LPAREN expr RPAREN            { $$ = $2; $$->parenthesized = 1; }
    ;

%%

/*
 * Called by Bison (parse.error custom) for every syntax error. We collect
 * what the parser expected and hand it to the plain-language explainer.
 */
static int yyreport_syntax_error(const yypcontext_t *ctx)
{
    yysymbol_kind_t expected[YYNTOKENS];
    int n = yypcontext_expected_tokens(ctx, expected, YYNTOKENS);
    SyntaxExpectation exp = { 0 };
    int wants_id = 0, wants_literal = 0;

    for (int i = 0; i < n; i++) {
        switch (expected[i]) {
        case YYSYMBOL_SEMI:        exp.expects_semi = 1; break;
        case YYSYMBOL_RPAREN:      exp.expects_rparen = 1; break;
        case YYSYMBOL_LPAREN:      exp.expects_lparen = 1; break;
        case YYSYMBOL_ID:          wants_id = 1; break;
        case YYSYMBOL_INT_LIT:
        case YYSYMBOL_FLOAT_LIT:
        case YYSYMBOL_CHAR_LIT:
        case YYSYMBOL_STRING_LIT:  wants_literal = 1; break;
        default: break;
        }
    }
    /* literals are only accepted where a whole expression may start */
    exp.expects_operand = wants_literal;
    exp.expects_name = wants_id && !wants_literal;

    syntax_explain(&exp);
    return syntax_error_count() > MAX_SYNTAX_ERRORS ? YYENOMEM : 0;
}

void yyerror(const char *message)
{
    diag_report(CAT_SYNTAX, lex_cur.line, lex_cur.col, "%s", message);
}

Node *parse_program(void)
{
    program_units = NULL;
    yyparse();

    Node *root = ast_new(N_PROGRAM, 1, 1);
    root->a = program_units;
    program_units = NULL;
    return root;
}
