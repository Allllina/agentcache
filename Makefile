CXX ?= c++
PYTHON ?= python3
FLAGS = -O3 -std=c++17 -Wall -Wextra -pedantic
.PHONY: check
check: mechanism/run gate/run live/replay parallel/run admission/run
	$(PYTHON) -c 'import sys; sys.exit("Assertions disabled") if not __debug__ else None'
	$(PYTHON) -m unittest discover -s tests
	$(PYTHON) engine/check_bundle.py
	$(PYTHON) engine/check_steps.py
	$(PYTHON) engine/check_a10.py
	$(PYTHON) engine/site_data.py --check
	./mechanism/run
	$(PYTHON) mechanism/check.py
	./gate/run
	$(PYTHON) gate/check.py
	./live/replay
	./parallel/run
	./admission/run
	$(PYTHON) live/test_probe.py
	$(PYTHON) live/check.py
	$(PYTHON) parallel/check.py
	$(PYTHON) cross/report.py
	$(PYTHON) admission/check.py
	$(PYTHON) adaptive/check.py
	$(PYTHON) engine/check_admit.py
	$(PYTHON) engine/check_duration.py
	$(PYTHON) engine/summarize_timing.py engine/evidence/timing-cpu.json | diff - engine/evidence/timing-cpu.csv
	$(PYTHON) engine/summarize_timing.py engine/evidence/timing-cpu2.json | diff - engine/evidence/timing-cpu2.csv

live/replay: live/replay.cpp live/cache.hpp
	$(CXX) $(FLAGS) $< -o $@
parallel/run: parallel/run.cpp parallel/scheduler.hpp mechanism/copies.hpp live/cache.hpp
	$(CXX) $(FLAGS) $< -o $@
admission/run: admission/run.cpp admission/replay.hpp gate/history.hpp parallel/scheduler.hpp mechanism/copies.hpp live/cache.hpp
	$(CXX) $(FLAGS) $< -o $@

.PHONY: engine-check engine-smoke
engine/reference: engine/reference.cpp parallel/scheduler.hpp mechanism/copies.hpp live/cache.hpp
	$(CXX) $(FLAGS) $< -o $@
engine-check: engine/reference
	$(PYTHON) engine/pool.py
	$(PYTHON) engine/compare.py
engine-smoke:
	$(PYTHON) engine/smoke.py

.PHONY: engine-admit
engine-admit:
	$(PYTHON) engine/admit.py

.PHONY: engine-duration
engine-duration:
	$(PYTHON) engine/duration.py

gate/run: gate/run.cpp admission/replay.hpp gate/history.hpp parallel/scheduler.hpp mechanism/copies.hpp live/cache.hpp
	$(CXX) $(FLAGS) $< -o $@

mechanism/run: mechanism/run.cpp admission/replay.hpp gate/history.hpp parallel/scheduler.hpp mechanism/copies.hpp live/cache.hpp
	$(CXX) $(FLAGS) $< -o $@
