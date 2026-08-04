LUALATEX ?= lualatex
BIBER ?= biber
PYTHON ?= .venv/bin/python

BUILD_DIR := build
BODY_PDF := $(BUILD_DIR)/body.pdf
FINAL_PDF := $(BUILD_DIR)/application.pdf
TEX_SOURCES := main.tex jsps-layout.sty references.bib $(wildcard sections/*.tex)
TEMPLATE_PDF := ../guidelines/template_blank.pdf

.PHONY: all verify clean

all: $(FINAL_PDF)

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

$(BODY_PDF): $(TEX_SOURCES) | $(BUILD_DIR)
	$(LUALATEX) -interaction=nonstopmode -halt-on-error -file-line-error \
		-output-directory=$(BUILD_DIR) -jobname=body main.tex
	$(BIBER) --input-directory=$(BUILD_DIR) --output-directory=$(BUILD_DIR) body
	$(LUALATEX) -interaction=nonstopmode -halt-on-error -file-line-error \
		-output-directory=$(BUILD_DIR) -jobname=body main.tex
	$(LUALATEX) -interaction=nonstopmode -halt-on-error -file-line-error \
		-output-directory=$(BUILD_DIR) -jobname=body main.tex

$(FINAL_PDF): $(BODY_PDF) $(TEMPLATE_PDF) template.sha256 tools/compose.py
	$(PYTHON) tools/compose.py \
		--template $(TEMPLATE_PDF) \
		--body $(BODY_PDF) \
		--output $(FINAL_PDF) \
		--hash-file template.sha256

verify: $(FINAL_PDF)
	$(PYTHON) tools/verify.py \
		--template $(TEMPLATE_PDF) \
		--output $(FINAL_PDF) \
		--hash-file template.sha256

clean:
	rm -f $(BUILD_DIR)/body.aux $(BUILD_DIR)/body.log $(BUILD_DIR)/body.out
	rm -f $(BUILD_DIR)/body.bbl $(BUILD_DIR)/body.bcf $(BUILD_DIR)/body.blg
	rm -f $(BUILD_DIR)/body.run.xml
	rm -f $(BODY_PDF) $(FINAL_PDF)
