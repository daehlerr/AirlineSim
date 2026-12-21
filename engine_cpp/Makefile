# AirlineSim C++ engine (to-do 452). make; make check GAME=/path/to/AirlineSimPy
CXX ?= g++
CXXFLAGS ?= -std=c++17 -O2 -Wall -Wextra -ffp-contract=off -pthread
NAMES = json game rules market day month flow fares actions actions2 policy policy_routes policy_fleet policy_rights stops
SRC = $(NAMES:%=src/%.cpp)
OBJ = $(NAMES:%=build/%.o)
PIC = $(NAMES:%=build_pic/%.o) build_pic/capi.o
HDR = src/game.hpp src/py.hpp src/json.hpp src/xmath.hpp src/calendar.hpp src/policy.hpp
all: roundtrip xmath_check market_check play fares_check libasim.so
build/%.o: src/%.cpp $(HDR)
	@mkdir -p build
	$(CXX) $(CXXFLAGS) -c -o $@ $<
build/policy.o: src/policy_tables.inc
build_pic/%.o: src/%.cpp $(HDR)
	@mkdir -p build_pic
	$(CXX) $(CXXFLAGS) -fPIC -c -o $@ $<
build_pic/policy.o: src/policy_tables.inc
libasim.so: $(PIC)
	$(CXX) $(CXXFLAGS) -shared -o $@ $(PIC)
roundtrip: tools/roundtrip.cpp src/json.cpp src/json.hpp
	$(CXX) $(CXXFLAGS) -o $@ tools/roundtrip.cpp src/json.cpp
xmath_check: tools/xmath_check.cpp src/xmath.hpp
	$(CXX) $(CXXFLAGS) -o $@ tools/xmath_check.cpp
market_check: tools/market_check.cpp $(OBJ)
	$(CXX) $(CXXFLAGS) -o $@ tools/market_check.cpp $(OBJ)
play: tools/play.cpp $(OBJ)
	$(CXX) $(CXXFLAGS) -o $@ tools/play.cpp $(OBJ)
fares_check: tools/fares_check.cpp $(OBJ)
	$(CXX) $(CXXFLAGS) -o $@ tools/fares_check.cpp $(OBJ)
# the library for Windows, built on Linux with the MinGW cross-compiler (apt install g++-mingw-w64-x86-64-posix); needs no other file
asim.dll: $(SRC) src/capi.cpp src/stops.cpp $(HDR)
	x86_64-w64-mingw32-g++ -std=c++17 -O2 -ffp-contract=off -pthread -shared -static -static-libgcc -static-libstdc++ -o $@ src/capi.cpp $(SRC)
# the library for a Mac, built on the Mac itself (Xcode's command line tools); not built or tested by us: run make selfcheck after it
libasim.dylib: $(SRC) src/capi.cpp $(HDR)
	$(CXX) -std=c++17 -O2 -ffp-contract=off -dynamiclib -o $@ src/capi.cpp $(SRC)
# does the library just built play as the Python game does? GAME is the AirlineSimPy folder (its data folder is read)
selfcheck:
	python3 tests/selfcheck.py --data $(GAME)/data
clean:
	rm -rf build build_pic libasim.so roundtrip xmath_check market_check play fares_check

# many threads read one fresh record at once: every lookup must find its key (the stop "KeyError: Price", build 86)
race_check: tools/race_check.cpp src/json.cpp src/json.hpp
	g++ -std=c++17 -O2 -pthread -o race_check tools/race_check.cpp src/json.cpp
