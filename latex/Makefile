LATEXMK ?= latexmk
PYTHON ?= .venv/bin/python

BUILD_DIR := build
BODY_PDF := $(BUILD_DIR)/body.pdf
FINAL_PDF := $(BUILD_DIR)/application.pdf
QUICK_BUILD_DIR := $(BUILD_DIR)/quick
QUICK_BODY_PDF := $(QUICK_BUILD_DIR)/body.pdf
FIGURE_BUILD_DIR := $(BUILD_DIR)/research-plan-aux
BUILD_SCHEMA_STAMP := $(BUILD_DIR)/.lightweight-references-v2

REFERENCE_BIB := references.bib
REFERENCE_TEX := references.tex
REFERENCE_GENERATOR := tools/generate_references.py
RESEARCH_PLAN_SOURCE := figures/research-plan.ltx
RESEARCH_PLAN_PDF := figures/research-plan.pdf
CONTACT_PIPELINE_SOURCE := figures/contact-pipeline.ltx
CONTACT_PIPELINE_PDF := figures/contact-pipeline.pdf
COLLABORATION_LOOP_SOURCE := figures/collaboration-loop.ltx
COLLABORATION_LOOP_PDF := figures/collaboration-loop.pdf
GENERATED_SOURCES := $(REFERENCE_TEX) $(RESEARCH_PLAN_PDF) \
	$(CONTACT_PIPELINE_PDF) $(COLLABORATION_LOOP_PDF)

LATEXMK_FLAGS := -lualatex \
	-interaction=nonstopmode -halt-on-error -file-line-error
TEX_SOURCES := main.tex jsps-layout.sty .latexmkrc $(REFERENCE_TEX) \
	$(wildcard sections/*.tex) $(wildcard figures/*)
TEMPLATE_PDF := ../guidelines/template_blank.pdf
FULL_COMPOSE := $(PYTHON) tools/compose.py \
	--template $(TEMPLATE_PDF) --body $(BODY_PDF) \
	--output $(FINAL_PDF) --hash-file template.sha256
QUICK_COMPOSE := $(PYTHON) tools/compose.py \
	--template $(TEMPLATE_PDF) --body $(QUICK_BODY_PDF) \
	--output $(FINAL_PDF) --hash-file template.sha256
VERIFY := $(PYTHON) tools/verify.py \
	--template $(TEMPLATE_PDF) --output $(FINAL_PDF) \
	--hash-file template.sha256

.PHONY: all quick watch submission verify clean

all: $(FINAL_PDF)

# Keep draft artifacts separate so a quick preview cannot make the full build
# appear up to date before the submission check.
quick: $(GENERATED_SOURCES) $(BUILD_SCHEMA_STAMP) | $(QUICK_BUILD_DIR)
	$(LATEXMK) $(LATEXMK_FLAGS) \
		-outdir=$(QUICK_BUILD_DIR) -jobname=body main.tex
	$(QUICK_COMPOSE)

watch: $(GENERATED_SOURCES) $(BUILD_SCHEMA_STAMP) | $(QUICK_BUILD_DIR)
	$(LATEXMK) -pvc -view=none $(LATEXMK_FLAGS) \
		-outdir=$(QUICK_BUILD_DIR) -jobname=body \
		-e '$$success_cmd = "$(QUICK_COMPOSE)";' main.tex

# Force every LaTeX pass again and verify the composed PDF.  This is intended
# for the final submission check; ordinary `make` remains incremental.
submission: $(GENERATED_SOURCES) $(BUILD_SCHEMA_STAMP) | $(BUILD_DIR)
	$(LATEXMK) -gg $(LATEXMK_FLAGS) \
		-outdir=$(BUILD_DIR) -jobname=body main.tex
	$(FULL_COMPOSE)
	$(VERIFY)

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

$(QUICK_BUILD_DIR): | $(BUILD_DIR)
	mkdir -p $(QUICK_BUILD_DIR)

$(FIGURE_BUILD_DIR): | $(BUILD_DIR)
	mkdir -p $(FIGURE_BUILD_DIR)

# Discard auxiliary files created by the former biblatex/Biber build exactly
# once.  They contain commands that are intentionally undefined now.
$(BUILD_SCHEMA_STAMP): | $(BUILD_DIR)
	rm -f $(BUILD_DIR)/body.aux $(BUILD_DIR)/body.bbl $(BUILD_DIR)/body.bcf
	rm -f $(BUILD_DIR)/body.blg $(BUILD_DIR)/body.fdb_latexmk
	rm -f $(BUILD_DIR)/body.fls $(BUILD_DIR)/body.run.xml
	rm -f $(QUICK_BUILD_DIR)/body.aux $(QUICK_BUILD_DIR)/body.bbl
	rm -f $(QUICK_BUILD_DIR)/body.bcf $(QUICK_BUILD_DIR)/body.blg
	rm -f $(QUICK_BUILD_DIR)/body.fdb_latexmk $(QUICK_BUILD_DIR)/body.fls
	rm -f $(QUICK_BUILD_DIR)/body.run.xml
	rm -rf $(BUILD_DIR)/figures
	touch $(BUILD_SCHEMA_STAMP)

$(REFERENCE_TEX): $(REFERENCE_BIB) $(REFERENCE_GENERATOR)
	$(PYTHON) $(REFERENCE_GENERATOR) \
		--input $(REFERENCE_BIB) --output $(REFERENCE_TEX)

$(RESEARCH_PLAN_PDF): $(RESEARCH_PLAN_SOURCE) | $(FIGURE_BUILD_DIR)
	$(LATEXMK) $(LATEXMK_FLAGS) \
		-auxdir=$(FIGURE_BUILD_DIR) -outdir=figures -jobname=research-plan \
		$(RESEARCH_PLAN_SOURCE)
	touch $(RESEARCH_PLAN_PDF)

$(CONTACT_PIPELINE_PDF): $(CONTACT_PIPELINE_SOURCE) | $(FIGURE_BUILD_DIR)
	$(LATEXMK) $(LATEXMK_FLAGS) \
		-auxdir=$(FIGURE_BUILD_DIR) -outdir=figures -jobname=contact-pipeline \
		$(CONTACT_PIPELINE_SOURCE)
	touch $(CONTACT_PIPELINE_PDF)

$(COLLABORATION_LOOP_PDF): $(COLLABORATION_LOOP_SOURCE) | $(FIGURE_BUILD_DIR)
	$(LATEXMK) $(LATEXMK_FLAGS) \
		-auxdir=$(FIGURE_BUILD_DIR) -outdir=figures -jobname=collaboration-loop \
		$(COLLABORATION_LOOP_SOURCE)
	touch $(COLLABORATION_LOOP_PDF)

$(BODY_PDF): $(TEX_SOURCES) $(GENERATED_SOURCES) $(BUILD_SCHEMA_STAMP) | $(BUILD_DIR)
	$(LATEXMK) $(LATEXMK_FLAGS) \
		-outdir=$(BUILD_DIR) -jobname=body main.tex

$(FINAL_PDF): $(BODY_PDF) $(TEMPLATE_PDF) template.sha256 tools/compose.py
	$(FULL_COMPOSE)

verify: $(FINAL_PDF)
	$(PYTHON) $(REFERENCE_GENERATOR) \
		--input $(REFERENCE_BIB) --output $(REFERENCE_TEX) --check
	$(VERIFY)

clean:
	rm -f $(BUILD_DIR)/body.aux $(BUILD_DIR)/body.log $(BUILD_DIR)/body.out
	rm -f $(BUILD_DIR)/body.bbl $(BUILD_DIR)/body.bcf $(BUILD_DIR)/body.blg
	rm -f $(BUILD_DIR)/body.fdb_latexmk $(BUILD_DIR)/body.fls
	rm -f $(BUILD_DIR)/body.run.xml
	rm -f $(BUILD_DIR)/.lightweight-references-v1 $(BUILD_SCHEMA_STAMP)
	rm -f $(BODY_PDF) $(FINAL_PDF)
	rm -f $(REFERENCE_TEX) $(RESEARCH_PLAN_PDF)
	rm -f $(CONTACT_PIPELINE_PDF) $(COLLABORATION_LOOP_PDF)
	rm -rf $(QUICK_BUILD_DIR) $(BUILD_DIR)/figures $(FIGURE_BUILD_DIR)
