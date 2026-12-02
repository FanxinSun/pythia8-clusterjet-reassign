# Suspected defect in Pythia 8's `ClusterJet`: an out-of-range read and an endless loop in `reassign()`

**Status.** A suspected defect, seen in the releases 8.317 and 8.318, built from their unchanged sources on arm64
macOS. Section 6 proposes a fix.

## 1. What happens

`ClusterJet::analyze()` can fail when preclustering and reassignment are both ON while a number of jets is forced
(`nJetMin = nJetMax`). After the preclustering, and again after each joining of two jets, `reassign()` gives every
particle to its nearest jet. If a jet is left with no particle, the loop at lines 654–681 of `src/Analysis.cc` ("Check
that no empty clusters after reassignments") moves the particle farthest from its own jet into the empty jet, and
repeats until no jet is empty. Three symptoms can be seen:

1. **An out-of-range read.** If no particle has a positive distance to its jet, the loop picks none: `iSplit` keeps
   its starting value, −1, and line 675 reads `particles[-1]`. AddressSanitizer, the compiler's memory checker
   (`-fsanitize=address`), reports this read as a heap-buffer-overflow when Pythia and the test program are compiled
   with it. Without AddressSanitizer, the calls to `analyze()` that reached this read did not return in the tests of
   this report (for the exceptions, on some specially made inputs, see section 5).
2. **An endless loop.** The particle moved can be the only one in its jet. That jet then becomes empty, and the next
   pass moves the particle back. The loop repeats itself exactly (section 4), and the call does not return.
3. **Jets that are not the sums of their particles.** When `precluster()` gives up an attempt and starts again, it
   keeps the jets of the attempt it gave up. With reassignment OFF, these jets are returned with the others, and such
   a jet is not the sum of the particles assigned to it (section 7).

The test program of section 3 shows each symptom: test event 1 the out-of-range read, test event 2 the endless loop,
test event 3 the wrong jets. Test event 4 is test event 1 with its particles moved off the axes, for comparison with
test event 1: it returns four jets.

## 2. Where

In `src/Analysis.cc` of 8.318, `ClusterJet::reassign()` starts at line 622, the loop is at lines 654–681, and the
out-of-range read is at line 675. `src/Analysis.cc` and `include/Pythia8/Analysis.h` are unchanged from 8.317. Only
8.317 and 8.318 have been tested.

The same loop, with `iSplit` starting at −1 and `particles[iSplit]` read without a check, is in the source of every
release from 8.060 to 8.318. In 8.095 to 8.318 a script that checks the code of `reassign()` in each release found it
(`tables/releases.tsv`). In 8.060 to 8.090 the code is not yet in a function called `reassign()`.

## 3. How to reproduce

`mymain01.cc` is a standalone test program, written for this report, to be built in Pythia's `examples/` folder. It
fills an event with seven photons and calls `ClusterJet("Lund", 1, 2, true, reassign).analyze(event, 0., 2.5, 4, 4)`:
the Lund measure, preclustering ON, reassignment ON (OFF for test event 3), `pTscale` = 2.5 GeV and four jets forced.
Before the call, the program prints a line naming the call; after it, what `analyze()` returned and the jets. If
`analyze()` has not returned 10 s after it was called, an alarm prints `analyze did not return within 10 s` on
standard error and ends the program with exit status 3. The number on the command line picks one of four test events:

- **Test event 1:** seven particles exactly along the three axes, with whole-number momenta (3 to 20 GeV). It shows
  the out-of-range read.
- **Test event 2:** seven particles with random directions and momenta below 1 GeV, taken from a failing event of
  the first random test (section 4). It shows the endless loop.
- **Test event 3:** seven particles with random directions and momenta below 0.3 GeV, taken from the random tests of
  section 5 and run with reassignment OFF. The program checks each jet against the particles assigned to it. It shows
  the wrong jets.
- **Test event 4:** test event 1 with each particle moved 2 to 12 degrees off its axis, for comparison with test
  event 1. It returns four jets.

To build and run it, unpack the 8.318 release, copy `mymain01.cc` into its `examples/` folder, and run from the
release's top folder (the one with `configure`):

```
./configure
make -j4
cd examples
make mymain01
./mymain01 1          # the test event: 1, 2, 3 or 4
```

To see the out-of-range read reported, do the same in a second unpacked copy, build with the sanitisers, and run the
program with leak detection OFF:

```
./configure --cxx-common='-O0 -g -fno-omit-frame-pointer -fsanitize=address,undefined -std=c++11 -fPIC'
make -j4
cd examples
make mymain01
ASAN_OPTIONS=detect_leaks=0 ./mymain01 1          # the test event: 1, 2, 3 or 4
```

**What each test event showed** (arm64 macOS 15.4.1, Apple clang 17.0.0; the full output is in `expected/`):

- Built normally (without the sanitisers): test events 1 and 2 print the line naming the call and nothing more: 10 s
  after the call, the alarm prints `analyze did not return within 10 s` on standard error, and the program ends with
  exit status 3. Test event 3 returns four jets and prints `the jets are not the sums of their
  particles (jet 1: mult 7 but 0 particles assigned)`. Test event 4 returns four jets.
- Built with the sanitisers: in test event 1, UndefinedBehaviorSanitizer first reports the index arithmetic in
  libc++'s `vector`. Then AddressSanitizer stops the program with the report below, and the program ends with SIGABRT
  (in a shell, `Abort trap: 6` and exit status 134). Test events 2 to 4 behave as in the normal build.
- A normal build with GCC 15.2.0 printed the same lines as the one with Apple clang (not in `expected/`).

Test event 1, built with the sanitisers (an excerpt; addresses and the process number cut):

```text
==<pid>==ERROR: AddressSanitizer: heap-buffer-overflow on address <addr> at pc <addr> bp <addr> sp <addr>
READ of size 4 at <addr> thread T0
    #0 <addr> in Pythia8::ClusterJet::reassign() Analysis.cc:675
    #1 <addr> in Pythia8::ClusterJet::analyze(Pythia8::Event const&, double, double, int, int) Analysis.cc:479
    #2 <addr> in main mymain01.cc:82
...
<addr> is located 52 bytes before 704-byte region [<addr>,<addr>)
```

The momenta of test event 1 are **whole numbers** along the axes, and the largest distance of a particle to its jet,
`dist2Max`, is exactly zero (section 4). Test events 2 and 3 have momenta with many decimals, so another compiler or
processor may give another result; every build of the unchanged sources tested for this report, with three compilers
on two macOS versions, gave the same result.

## 4. Why it happens

To follow the failing calls, a **debugger** was used on the unchanged source, together with an instrumented copy of
the class: the same code, with added lines that record the state of `precluster()` and of the loop, and that stop the
call just before the out-of-range read or once the loop's state repeats.

- **The out-of-range read (test event 1).** AddressSanitizer stops test event 1 at line 675, on a read just before
  the start of `particles`. The instrumented copy shows the state just before this read: one jet is empty, no particle
  has a positive distance to its jet (`dist2Max = 0`), so `iSplit` is still −1. A debugger on the unchanged source
  shows the same values for these seven particles, in a run with preclustering OFF.
- **The endless loop (test event 2).** The first random test, smaller than those of section 5, made 3,600 calls to
  `analyze()` on random events with preclustering ON, and 34 of these calls failed. Test event 2 is the event of one
  of these 34 calls. All 34 failed in the same way: the loop's state (which jet each particle is in, and each jet's
  multiplicity and momentum) repeated exactly every two passes. One particle moves back and forth between two jets, and each move
  leaves the jet it came from empty. Its distance to its jet is zero up to rounding (below 10⁻¹⁶ of its squared
  momentum). A debugger on the unchanged source shows the same in one of these events.
- **Where the empty jets come from, in random events.** When `precluster()` gives up an attempt and starts again with
  a smaller distance (lines 557–614), the jets of the attempt it gave up stay in `jets`. In a debugger, on one failing
  event, `precluster()` returned 8 jets for 7 particles. In the first random test, each of the 34 failing calls
  left `precluster()` with more jets than particles, so after the reassignment at least one jet had to be empty. In
  none of the calls that returned did `precluster()` leave more jets than particles. A copy of the class that empties
  `jets` at the start of each attempt returns four jets in all 34 calls.

## 5. When it happens

For this report, `ClusterJet` of 8.318 was run on large numbers of random events: photons with random directions,
and momenta drawn evenly from one range, 20,000 events for each combination of settings, number of particles and
momentum range. The instrumented copy of section 4 sorted each event into one of three outcomes: the call returned,
it reached the out-of-range read, or it entered the endless loop (Apple clang 15.0.0, arm64 macOS 14.4).

In these random events, the out-of-range read and the endless loop needed all three settings: preclustering ON,
reassignment ON, and a number of jets forced (`nJetMin = nJetMax = N`; ranges with `nJetMin < nJetMax` were not
tested). None of 7.2 million events failed with preclustering OFF (N = 4; three measures, reassignment ON or OFF), and
none of 4.3 million with no number of jets forced. With the Lund measure and all three settings ON, about 50,000 of
7.2 million events failed (0.7%). Among those 7.2 million events, the failures cover the following range:

- **The number of jets forced:** every N tested (2, 3, 4, 5, 6 and 8), more often at larger N: about 16 events in a
  million at N = 2, and 2.7% of events at N = 8.
- **The number of particles:** at least N + 3, since the class preclusters only above N + 2 particles (line 477); so
  at least 5, as N was at least 2. Failures were most frequent with N + 3 particles, and rarer with each particle
  more (up to N + 12 tested).
- **The momenta:** low compared with `pTscale` (2.5 GeV). Nearly all failing events had momenta between 0.05 and
  1.2 GeV; 12 had 1 to 5 GeV, and none 5 to 45 GeV.

Other tests:

- **The distance measure:** Lund, JADE and Durham fail at about the same rate, about 0.2% of events each (N = 4,
  momenta up to 1.2 GeV, 720,000 events per measure).
- **Particles with mass** (charged pions) fail as well.
- **Events generated by Pythia:** e⁺e⁻ → hadrons with the settings of `examples/main301.cc`, 100,000 events at each
  of 10.6, 91.2 and 200 GeV, with preclustering and reassignment ON and four jets forced. At 10.6 GeV, 9 events went
  into the endless loop with Lund and 6 with Durham; at 91.2 and 200 GeV, none did.
- **Specially made inputs** fail more easily. Events whose particles all lie exactly along the axes, like test event
  1, fail even with preclustering OFF. In events whose particles all point along three directions, many particles
  are parallel up to rounding errors. On such events, in a build without the sanitisers, some calls to `analyze()`
  returned after the out-of-range read, a few of them with wrong jets, and a few of those runs then aborted.

`tables/grids.tsv` lists every test and its results. The plots show the 7.2 million events with the Lund
measure:

![Failing events by the number of jets forced](plots/failing-by-N.svg) ![Failing events by the number of particles above N](plots/failing-by-multiplicity.svg) ![Failing events by the momentum range](plots/failing-by-band.svg)

## 6. A proposed fix

**The proposed fix is `patches/fix-guards.patch`.** Pythia's manual says the class is "a.k.a. LUCLUS and PYCLUS".
LUCLUS in JETSET 7.4 has guards here that `reassign()` lacks, and this patch adds two of them: a particle may be split
off only from a jet that holds more than one particle, and when no particle can be split off, the analysis fails. The
first guard removes the move that the endless loop repeats; the second replaces the out-of-range read by a failure.
On all random events and all calls on events generated by Pythia that were tested, the guard patch changes no result
that the unchanged 8.318 returns (see below).

If it's preferred that every result the unchanged 8.318 returns without the out-of-range read stays the same, even on
specially made inputs, `patches/fix-minimal.patch` does that: it keeps the current choice of particle, adds only the
second guard, and ends the loop after 10,000 passes.

Both patches make `reassign()` return `bool`. When it fails, `analyze()` returns `false` and prints a new error line
in the class's style, with LUCLUS's words: " PYTHIA Error in ClusterJet::reassign: failed to reconstruct as
requested". As with the class's other errors, the line is printed at most `TIMESTOPRINT` times, and the failure is
counted in `nError()`. Neither patch changes `precluster()`.

To try the guard patch, copy both patch files into the top folder of the first copy of section 3 (built without the
sanitisers), and run from there:

```
patch -p1 < fix-guards.patch
make -j4
cd examples
make mymain01
./mymain01 1          # the test event: 1, 2, 3 or 4
```

To switch to the minimal patch, run `patch -R -p1 < fix-guards.patch` and then `patch -p1 < fix-minimal.patch` in the
top folder, and the last four lines above again.

With either patch, test events 1 and 2 print the error line and `analyze returned false, size() = 0` on standard
output; test event 3 is unchanged, while test event 4 returns four jets.

Measured on full builds of each patched 8.318 (arm64 macOS 14.4; Apple clang 15.0.0, its sanitisers, and g++ 15.2.0;
`tables/patches*.tsv`):

- With either patch, no event reads out of range or loops, and the sanitiser builds report nothing, neither on
  240,000 random events nor on the events on which the unchanged 8.318 reaches the out-of-range read
  (`tables/sanitiser-patches.tsv`).
- With either patch, every event that returns in the unchanged 8.318 returns the same result, bit for bit, with both
  compilers: about 28 million random events and 10.8 million calls on events generated by Pythia.
- The two patches differ only on the specially made inputs whose directions are parallel up to rounding (two groups
  of 10,000 events). On these inputs, the guard patch changes 46 (clang) or 43 (g++) of the results that the
  unchanged 8.318 returns, and returns jets that are the sums of their particles for more than 7,600 events on which
  the unchanged 8.318 does not return. The minimal patch keeps every result that the unchanged 8.318 returns without
  the out-of-range read, and returns `false` for the others.
- An independent copy of the class with the same two guards, written separately, gives the same results as the guard
  patch on all 1.2 million events at N = 4 of section 5 (the same 1,340 fail on both).
- The minimal patch's limit has a wide margin: with 100 passes instead of 10,000, every event gives the same result.

## 7. A question: the jets of an abandoned attempt

When `precluster()` gives up an attempt and starts again with a smaller distance (lines 557–614), the jets it has
already made stay in `jets`. With reassignment OFF, they are returned: test event 3 gets four jets of multiplicity 7
each, while no particle is assigned to one of them. This happened in about 620,000 of 3.6 million random events with
preclustering ON and reassignment OFF (17%), and in about 7,100 of 2.7 million calls on events generated by Pythia.
Clearing the list at the start of each attempt (tried on top of the guard patch) removes all such jets, but with the
list cleared, about one in five of the results that the unchanged 8.318 returns for the 7.2 million events of
section 5 come out different (`tables/restart.tsv`). Is it intended?

## 8. How it was found

An analysis clustered events with `ClusterJet`, with the Lund measure, reassignment ON and four jets forced. It
stopped with a segmentation fault inside `ClusterJet::reassign()` on its first real data file.

## Files

- `mymain01.cc` and `patches/`: the test program of section 3 and the two patches of section 6.
- `expected/`: the full output of every run in sections 3 and 6 (Apple clang 17.0.0), one file per build and test
  event N: `plain.N.txt` built normally, `asan.N.txt` with the sanitisers, `guards.N.txt` and `minimal.N.txt` with
  each patch.
- `tables/`: the numbers behind this text, each table with its source. The tables name the tests by letters: A, the
  7.2 million events with the Lund measure; B, the three measures, with preclustering and reassignment each ON or
  OFF; C, no number of jets forced; M, particles with mass; D, the specially made inputs; E, the events generated by
  Pythia. `grids.tsv` describes each.
- `plots/`: the three plots, and `make_plots.py`, which redraws them from `tables/`.
- `MANIFEST.txt`: the SHA-256 of every file.
