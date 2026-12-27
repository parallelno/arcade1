SHELL := cmd.exe
TOOLS := tools/local
PYTHON := .venv/env/Scripts/python.exe
ASM := $(TOOLS)/v6asm/target/release/v6asm.exe
FDD := $(TOOLS)/v6asm/target/release/v6fdd.exe
GEL := $(TOOLS)/v6gel/engine
DEV := $(TOOLS)/devector
FLAGS := -D STACK_MAIN_PROGRAM_ADDR=0x7ffe -f obj
SCENES := BRIDGE LEDGE ARENA OPEN CUBE REPLAY HELLO CONRAD TIME IAN WATCH
SCENES += A1 D1 A2 C2 D2 E2 F2 A3 B3 C3 D3 E3 F3 A4 B4 C4 D4 E4 F4 A5 B5 C5 D5
SHEETS := $(addprefix build/,$(addsuffix .BIN,POSES ACTIONS EFFECTS ROLL WORLD RUN))
ACTORS := $(addprefix build/ACT,$(addsuffix .BIN,0 1 2 3 4 5 6 7 8 9 10 11))
ASSETS := $(addprefix build/,$(addsuffix .BIN,$(SCENES) MUSIC))
RAW := $(addprefix build/,$(addsuffix .raw,$(SCENES) MUSIC))
CLANG := $(TOOLS)/v6clang/bin/clang.exe
TARGET := -target i8080-unknown-v6clang
ENGINE := $(wildcard $(GEL)/*.asm $(GEL)/*/*.asm $(GEL)/*/*/*.asm)
DATA := build/animation.h build/screens.h build/rooms.inc build/encounters.inc build/points.inc

.DELETE_ON_ERROR:
.PHONY: all run test test-editors anim-editor screen-editor
all: build/arcade.fdd build/arcade.map

build:
	"$(PYTHON)" -c "from pathlib import Path; Path('build').mkdir(exist_ok=True)"

REF := ref/The\ Quest\ for\ Identity\ -
$(REF)\ gameplay.mp4:
	@echo Missing local gameplay recording. See "Required local recording" in README.md. 1>&2
	@exit /b 1

$(SHEETS) $(ASSETS) $(RAW) build/sfx.asm build/world.asm &: src/assets.py src/mutant.png ref/gameplay01.mp4 $(REF)\ gameplay.mp4 \
    $(REF)\ jump\ and\ fall.mp4 \
    $(REF)\ Playable\ Characters.png $(REF)\ Enemies\ -\ Small\ Robot.png \
    $(REF)\ Levels\ -\ Stage\ 01_\ Titan\ Jungle.png $(REF)\ Miscellaneous\ -\ Font.png \
    $(TOOLS)/zx0/salvador.exe $(TOOLS)/ffmpeg/ffmpeg.exe | build
	"$(PYTHON)" src\assets.py

build/v6.o: Makefile $(ASM) $(GEL)/v6.asm $(ENGINE) | build
	"$(ASM)" "$(GEL)/v6.asm" -I "$(GEL)" $(FLAGS) -D V6_FDD=1 -D V6_CONTROLS=1 -D V6_MUSIC=1 -D V6_INTERRUPTIONS=1 -D V6_CHARS=1 -D V6_HERO=0 -D V6_ROOMS=0 -D V6_VFX=0 -o build\v6.o

$(ACTORS) build/sprites.asm build/motion.h build/MOTION.raw &: src/pack.py src/mutant.png $(SHEETS) src/animation.json | build
	"$(PYTHON)" src\pack.py

build/main.o: src/main.asm src/compose.asm Makefile $(ASM) $(GEL)/v6.asm $(ENGINE) $(ASSETS) $(ACTORS) build/sprites.asm build/sfx.asm build/world.asm | build
	"$(ASM)" src\main.asm -I "$(GEL)" $(FLAGS) -o build\main.o

$(DATA) &: src/animation.json src/screens.json scripts/project.py | build
	"$(PYTHON)" scripts\project.py

build/game.o: src/game.c src/stage.h Makefile $(CLANG) $(DATA) build/motion.h | build
	"$(CLANG)" $(TARGET) -I. -ffreestanding -Os -fno-inline-functions -Wall -Wextra -Werror -c src\game.c -o build\game.o

build/arcade.rom build/arcade.map &: build/main.o build/game.o build/v6.o
	"$(CLANG)" $(TARGET) -nostdlib build\main.o build\game.o build\v6.o -Wl,-Map,build\arcade.map -o build\arcade.rom
	"$(PYTHON)" -c "import re,pathlib,sys; m=re.search(r'(?m)^\s*([0-9a-f]+).*__bss_end =',pathlib.Path('build/arcade.map').read_text()); m or sys.exit('Missing __bss_end in linker map'); int(m[1],16)<0x7c00 or sys.exit('Stack overlap: __bss_end = 0x'+m[1])"

build/arcade.fdd: build/arcade.rom $(FDD) $(ASSETS) $(ACTORS)
	"$(FDD)" --boot build\arcade.rom $(foreach file,$(ASSETS) $(ACTORS),-i $(subst /,\,$(file))) -o build\arcade.fdd

run: all
	"$(PYTHON)" -c "import json,pathlib; pathlib.Path('build/settings.json').write_text(json.dumps(dict(bootPath='boot/boots.bin')))"
	cd /d "$(subst /,\,$(DEV))" && devector.exe -settingsPath "$(subst /,\,$(CURDIR))\build\settings.json" -path "$(subst /,\,$(CURDIR))\build\arcade.fdd"

test: all $(RAW) build/MOTION.raw
	"$(PYTHON)" src\test.py

test-editors: $(SHEETS) $(RAW) build/MOTION.raw build/motion.h
	"$(PYTHON)" -B scripts\test_editors.py

anim-editor: $(SHEETS) $(RAW) build/MOTION.raw build/motion.h
	"$(PYTHON)" -B scripts\anim_editor.py

screen-editor: $(SHEETS) $(RAW)
	"$(PYTHON)" -B scripts\screen_editor.py
