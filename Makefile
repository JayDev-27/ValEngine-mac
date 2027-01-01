# The Mac build. It only needs the command line tools of Apple:  make -j8 test
# (Windows goes on with CMakeLists.txt.)
OUT := build/mac
CXX := clang++
# without fused operations the rules round as they do on Windows
CXXFLAGS := -std=c++20 -O2 -g -Wall -Wextra -ffp-contract=off -mmacosx-version-min=14.0 -Isrc -I$(OUT)/generated -MMD -MP

# the same list of CMakeLists.txt
RULES := $(shell python3 tools/mac/sources.py val_rules)
TESTS := abilities chat movement recoil bots crosshair rhythm light attack_drill defense_drill drill_code spike narration walls ways scene
RULES_O := $(RULES:%.cpp=$(OUT)/%.o)

# what turns the shaders of Direct3D into those of Metal
VKD3D := third_party/vkd3d
VKD3D_O := $(patsubst %.c,$(OUT)/%.o,$(wildcard $(VKD3D)/libs/*/*.c))
VKD3D_FLAGS := -std=gnu11 -O2 -w -mmacosx-version-min=14.0 -include $(VKD3D)/build/config.h -I$(VKD3D)/build -I$(VKD3D)/include \
	-I$(VKD3D)/include/private -I$(VKD3D)/libs/vkd3d-shader -Ithird_party/khronos -MMD -MP
CROSS_O := $(patsubst %.cpp,$(OUT)/%.o,$(wildcard third_party/spirv-cross/*.cpp))
CHAIN_FLAGS := -I$(VKD3D)/include -Ithird_party/spirv-cross
CHAIN := $(OUT)/src/platform/mac/shader_chain.o $(OUT)/libspirvcross.a $(OUT)/libvkd3d.a

# the game itself: the files of Windows that have one of their own here stay out
GAME_FLAGS := -Isrc/platform/mac/include -Ithird_party/imgui -Ithird_party/imgui/backends -include src/platform/mac/include/msvc.h \
	-Wno-missing-field-initializers -Wno-missing-braces
NOT_HERE := src/engine/video/video_player.cpp src/app/file_picker.cpp src/app/window.cpp
GAME := $(filter-out $(NOT_HERE),$(shell for t in val_engine val_game ValEngine; do python3 tools/mac/sources.py $$t; done))
MAC := $(filter-out src/platform/mac/shader_chain.cpp,$(wildcard src/platform/mac/*.cpp src/platform/mac/*.mm))
IMGUI := $(addprefix third_party/imgui/,imgui.cpp imgui_draw.cpp imgui_tables.cpp imgui_widgets.cpp backends/imgui_impl_dx11.cpp)
GAME_O := $(GAME:%.cpp=$(OUT)/%.o)
MAC_O := $(addprefix $(OUT)/,$(addsuffix .o,$(basename $(MAC))))
IMGUI_O := $(IMGUI:%.cpp=$(OUT)/%.o)
GRAPHICS_O := $(addprefix $(OUT)/src/platform/mac/,metal_d3d11.o d3dcompile.o)
FRAMEWORKS := $(addprefix -framework ,AppKit Metal QuartzCore CoreText AudioToolbox CoreAudio AVFoundation CoreMedia CoreVideo UniformTypeIdentifiers Carbon) -lz

.PHONY: all game test run-shaders run-graphics run-sound $(TESTS:%=run-%)
.SECONDARY:
all: game $(TESTS:%=$(OUT)/%_tests) $(OUT)/shader_chain_tests $(OUT)/d3d11_tests
game: $(OUT)/app/ValEngine

$(OUT)/generated/data_versions_text.h: src/engine/core/data_versions_text.h.in data_versions.txt tools/mac/configure.py
	@mkdir -p $(@D)
	python3 tools/mac/configure.py $< data_versions.txt $@
$(OUT)/src/engine/core/data_versions.o: $(OUT)/generated/data_versions_text.h

$(OUT)/%.o: %.cpp Makefile
	@mkdir -p $(@D)
	$(CXX) $(CXXFLAGS) -DSTATS_FILE='"$(CURDIR)/tests/weapon_stats.txt"' -c $< -o $@

# the parsers come already made
%.c: %.y
%.c: %.l
$(VKD3D_O): $(OUT)/%.o: %.c Makefile
	@mkdir -p $(@D)
	clang $(VKD3D_FLAGS) -c $< -o $@
$(OUT)/libvkd3d.a: $(VKD3D_O)
	libtool -static -o $@ $^
$(CROSS_O): CXXFLAGS := -std=c++17 -O2 -w -mmacosx-version-min=14.0 -Ithird_party/spirv-cross -MMD -MP
$(OUT)/libspirvcross.a: $(CROSS_O)
	libtool -static -o $@ $^
$(OUT)/src/platform/mac/shader_chain.o $(OUT)/src/platform/mac/d3dcompile.o: CXXFLAGS += $(CHAIN_FLAGS)

$(OUT)/%.o: %.mm Makefile
	@mkdir -p $(@D)
	$(CXX) $(CXXFLAGS) -fobjc-arc -c $< -o $@

$(GAME_O) $(MAC_O) $(IMGUI_O) $(OUT)/tests/mac/d3d11_tests.o $(OUT)/tests/mac/no_window.o: CXXFLAGS += $(GAME_FLAGS)
$(OUT)/app/ValEngine: $(GAME_O) $(MAC_O) $(IMGUI_O) $(OUT)/libval_rules.a $(CHAIN)
	@mkdir -p $(@D)
	$(CXX) -mmacosx-version-min=14.0 $^ $(FRAMEWORKS) -o $@
$(OUT)/d3d11_tests: $(OUT)/tests/mac/d3d11_tests.o $(OUT)/tests/mac/no_window.o $(GRAPHICS_O) $(CHAIN)
	$(CXX) -mmacosx-version-min=14.0 $^ -framework Foundation -framework Metal -framework QuartzCore -o $@

$(OUT)/tests/mac/sound_tests.o: CXXFLAGS += $(GAME_FLAGS)
$(OUT)/mac_sound_tests: $(OUT)/tests/mac/sound_tests.o $(OUT)/src/platform/mac/mac_sound.o $(OUT)/src/engine/audio/sound.o
	$(CXX) -mmacosx-version-min=14.0 $^ -framework AudioToolbox -framework CoreAudio -framework Foundation -o $@

$(OUT)/libval_rules.a: $(RULES_O)
	libtool -static -o $@ $^

$(OUT)/%_tests: $(OUT)/tests/%_tests.o $(OUT)/libval_rules.a
	$(CXX) -mmacosx-version-min=14.0 $^ -o $@

$(OUT)/shader_chain_tests: $(OUT)/tests/mac/shader_chain_tests.o $(CHAIN)
	$(CXX) -mmacosx-version-min=14.0 $^ -framework Foundation -framework Metal -o $@

test: $(TESTS:%=run-%) run-shaders run-graphics run-sound
run-sound: $(OUT)/mac_sound_tests
	@if $< > $(OUT)/sound.log 2>&1; then echo "pass sound ($$(grep -c '^ok' $(OUT)/sound.log) checks)"; \
	else echo "FAIL sound"; grep -v '^ok' $(OUT)/sound.log | head -20; exit 1; fi
run-graphics: $(OUT)/d3d11_tests
	@if MTL_DEBUG_LAYER=1 $< > $(OUT)/graphics.log 2>&1; then echo "pass graphics ($$(grep -c '^ok' $(OUT)/graphics.log) checks)"; \
	else echo "FAIL graphics"; grep -v '^ok' $(OUT)/graphics.log | head -20; exit 1; fi
run-shaders: $(OUT)/shader_chain_tests
	@python3 tools/mac/list_shaders.py src $(OUT)/hlsl > /dev/null
	@if $< $(OUT)/hlsl > $(OUT)/shaders.log 2>&1; then echo "pass shaders ($$(grep -c '^ok' $(OUT)/shaders.log) programs)"; \
	else echo "FAIL shaders"; grep -v '^ok' $(OUT)/shaders.log | head -20; exit 1; fi
$(TESTS:%=run-%): run-%: $(OUT)/%_tests
	@if $< > $(OUT)/$*.log 2>&1; then echo "pass $* ($$(grep -c '^ok' $(OUT)/$*.log) checks)"; \
	else echo "FAIL $*"; grep -v '^ok' $(OUT)/$*.log | head -20; exit 1; fi

-include $(shell find $(OUT) -name '*.d' 2>/dev/null)
