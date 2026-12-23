CXX ?= c++
PYTHON ?= python3
FLAGS = -O3 -std=c++17 -Wall -Wextra -pedantic
.PHONY: check
check: live/replay parallel/run admission/run
	./live/replay
	./parallel/run
	./admission/run
	$(PYTHON) live/test_probe.py
	$(PYTHON) live/check.py
	$(PYTHON) parallel/check.py
	$(PYTHON) cross/report.py
	$(PYTHON) admission/check.py
	$(PYTHON) adaptive/check.py

live/replay: live/replay.cpp live/cache.hpp
	$(CXX) $(FLAGS) $< -o $@
parallel/run: parallel/run.cpp parallel/scheduler.hpp live/cache.hpp
	$(CXX) $(FLAGS) $< -o $@
admission/run: admission/run.cpp parallel/scheduler.hpp live/cache.hpp
	$(CXX) $(FLAGS) $< -o $@
