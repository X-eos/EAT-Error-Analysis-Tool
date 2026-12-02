# EAT - Error Analysis Tool
#
#   make            build the analyzer  (build/eat)
#   make run        build and start the GUI
#   make test       run the regression tests
#   make samples    run the analyzer on every sample program
#   make clean      remove build output

CC      ?= gcc
CFLAGS  ?= -std=c11 -O2 -Wall -Wextra -Wno-unused-function
FLEX    ?= flex
PYTHON  ?= python3

# Bison >= 3.6 is required (custom syntax-error reporting). macOS ships 2.3,
# so prefer a Homebrew installation when the default one is too old.
BISON ?= $(shell for b in bison /opt/homebrew/opt/bison/bin/bison /usr/local/opt/bison/bin/bison win_bison; do \
            v=$$($$b --version 2>/dev/null | head -1 | sed -E 's/.* ([0-9]+)\.([0-9]+).*/\1 \2/'); \
            set -- $$v; if [ -n "$$1" ] && { [ $$1 -gt 3 ] || { [ $$1 -eq 3 ] && [ $$2 -ge 6 ]; }; }; then echo $$b; break; fi; \
         done)

SRC_DIR   := analyzer/src
INC_DIR   := analyzer/include
BUILD_DIR := build
GEN_DIR   := $(BUILD_DIR)/generated
OBJ_DIR   := $(BUILD_DIR)/obj

ifeq ($(OS),Windows_NT)
  TARGET := $(BUILD_DIR)/eat.exe
else
  TARGET := $(BUILD_DIR)/eat
endif

C_SOURCES := ast.c diagnostics.c logical.c main.c report.c semantic.c symtab.c syntax.c toklog.c types.c
OBJECTS   := $(addprefix $(OBJ_DIR)/,$(C_SOURCES:.c=.o)) $(OBJ_DIR)/parser.tab.o $(OBJ_DIR)/lex.yy.o
HEADERS   := $(wildcard $(INC_DIR)/*.h)
CPPFLAGS  := -I$(INC_DIR) -I$(GEN_DIR)

.PHONY: all run test samples clean check-bison

all: $(TARGET)

$(TARGET): $(OBJECTS)
	$(CC) $(CFLAGS) -o $@ $^

check-bison:
	@if [ -z "$(BISON)" ]; then \
	    echo "error: Bison 3.6 or newer is required (macOS: brew install bison)"; exit 1; fi

$(GEN_DIR)/parser.tab.c $(GEN_DIR)/parser.tab.h: $(SRC_DIR)/parser.y | check-bison $(GEN_DIR)
	$(BISON) -Wall -Werror -d -o $(GEN_DIR)/parser.tab.c $<

$(GEN_DIR)/lex.yy.c: $(SRC_DIR)/lexer.l $(GEN_DIR)/parser.tab.h | $(GEN_DIR)
	$(FLEX) -o $@ $<

$(OBJ_DIR)/parser.tab.o: $(GEN_DIR)/parser.tab.c $(HEADERS) | $(OBJ_DIR)
	$(CC) $(CFLAGS) $(CPPFLAGS) -c -o $@ $<

$(OBJ_DIR)/lex.yy.o: $(GEN_DIR)/lex.yy.c $(HEADERS) | $(OBJ_DIR)
	$(CC) $(CFLAGS) -Wno-sign-compare $(CPPFLAGS) -c -o $@ $<

$(OBJ_DIR)/%.o: $(SRC_DIR)/%.c $(HEADERS) $(GEN_DIR)/parser.tab.h | $(OBJ_DIR)
	$(CC) $(CFLAGS) $(CPPFLAGS) -c -o $@ $<

$(GEN_DIR) $(OBJ_DIR):
	mkdir -p $@

run: $(TARGET)
	$(PYTHON) gui/main.py

test: $(TARGET)
	$(PYTHON) tests/run_tests.py

samples: $(TARGET)
	@for f in samples/*.c; do echo "== $$f"; ./$(TARGET) $$f; echo; done

clean:
	rm -rf $(BUILD_DIR)
