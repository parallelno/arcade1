TOOLS := ..\..\tools
ASM := $(TOOLS)\v6asm\target\release\v6asm.exe
FDD := $(TOOLS)\v6asm\target\release\v6fdd.exe
GEL := $(TOOLS)\v6gel\engine
DEV := $(TOOLS)\Devector\devector
FLAGS := -D STACK_MAIN_PROGRAM_ADDR=0x7ffe -f obj
SCENES := BRIDGE LEDGE ARENA OPEN CUBE REPLAY HELLO CONRAD TIME IAN WATCH
SCENES += A1 D1 A2 C2 D2 E2 F2 A3 B3 C3 D3 E3 F3 A4 B4 C4 D4 E4 F4 A5 B5 C5 D5
ASSETS := $(addprefix build/,$(addsuffix .BIN,$(SCENES) POSES ACTIONS EFFECTS ROLL MUSIC WORLD RUN))
RAW := $(addprefix build/,$(addsuffix .raw,$(SCENES) MUSIC))
CLANG := ..\..\llvm-build\bin\clang.exe -target i8080-unknown-v6clang

.PHONY: all run test test-editors anim-editor screen-editor
all: build/arcade.fdd

build:
	python -c "from pathlib import Path; Path('build').mkdir(exist_ok=True)"

REF := ref/The\ Quest\ for\ Identity\ -
$(ASSETS) $(RAW) build/sfx.asm build/world.asm &: assets.py ref/gameplay01.mp4 $(REF)\ gameplay.mp4 \
    $(REF)\ jump\ and\ fall.mp4 \
    $(REF)\ Playable\ Characters.png $(REF)\ Enemies\ -\ Small\ Robot.png \
    $(REF)\ Levels\ -\ Stage\ 01_\ Titan\ Jungle.png $(REF)\ Miscellaneous\ -\ Font.png | build
	python assets.py

build/v6.o: Makefile $(wildcard ../../tools/v6gel/engine/*.asm ../../tools/v6gel/engine/*/*.asm) | build
	cd $(GEL) && ..\..\v6asm\target\release\v6asm.exe v6.asm $(FLAGS) -D V6_FDD=1 -D V6_CONTROLS=1 -D V6_MUSIC=1 -D V6_INTERRUPTIONS=1 -D V6_CHARS=1 -D V6_HERO=0 -D V6_ROOMS=0 -D V6_VFX=0 -o ..\..\..\temp\arcade\build\v6.o

build/main.o: main.asm Makefile $(ASSETS) build/sfx.asm build/world.asm | build
	$(ASM) main.asm $(FLAGS) -o build\main.o

DATA := build/animation.h build/screens.h build/rooms.inc build/encounters.inc build/points.inc
$(DATA) &: animation.json screens.json scripts/project.py | build
	python scripts\project.py

build/game.o: game.c stage.h Makefile $(DATA) | build
	$(CLANG) -ffreestanding -Os -fno-inline-functions -Wall -Wextra -Werror -c game.c -o build\game.o

build/arcade.rom: build/main.o build/game.o build/v6.o
	$(CLANG) -nostdlib build\main.o build\game.o build\v6.o -Wl,-Map,build\arcade.map -o build\arcade.rom
	python -c "import re,pathlib; m=re.search(r'(?m)^\s*([0-9a-f]+).*__bss_end =',pathlib.Path('build/arcade.map').read_text()); assert int(m[1],16)<0x7c00, 'stack overlap'"

build/arcade.fdd: build/arcade.rom $(ASSETS)
	$(FDD) --boot build\arcade.rom $(foreach file,$(ASSETS),-i $(subst /,\,$(file))) -o build\arcade.fdd

run: all
	python -c "import json,pathlib; pathlib.Path('build/settings.json').write_text(json.dumps(dict(bootPath='boot/boots.bin')))"
	$(DEV)\devector.exe -settingsPath "$(subst /,\,$(CURDIR))\build\settings.json" -path "$(subst /,\,$(CURDIR))\build\arcade.fdd"

test: all $(RAW)
	python test.py

test-editors: $(ASSETS) $(RAW)
	python -B scripts\test_editors.py

anim-editor: $(ASSETS) $(RAW)
	python scripts\anim_editor.py

screen-editor: $(ASSETS) $(RAW)
	python scripts\screen_editor.py
