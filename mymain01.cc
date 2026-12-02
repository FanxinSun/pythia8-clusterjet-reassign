// mymain01.cc: calls Pythia8::ClusterJet on one small event, chosen by the argument N (1 to 4):
// 1 seven particles exactly along the axes, 2 a soft event, 3 jets checked against their particles, 4 a control.
// It prints what analyze() returns and the jets; an alarm ends a call that does not return within 10 s (exit 3).
// Build and run from examples/:  make mymain01  and then  ./mymain01 N
// PYTHIA is licensed under the GNU General Public License, version 2 or later; see COPYING.

#include "Pythia8/Pythia.h"
#include <csignal>
#include <unistd.h>
using namespace Pythia8;

struct Pt { double px, py, pz, e; };
static const Pt c1[] = {  // case 1: the reproducer
  { 20., 0., 0., 20. },
  { 10., 0., 0., 10. },
  { 0., 15., 0., 15. },
  { 0., 5., 0., 5. },
  { 0., 0., 12., 12. },
  { 0., 0., 8., 8. },
  { 0., 0., 3., 3. },
};
static const Pt c2[] = {  // case 2: 7 particles of a soft event that does not return
  { -0.47167912750698987, -0.018127463503266886, 0.45653679443008283, 0.65668535001727668 },
  { -0.0087557286418314256, -0.35071184018051588, -0.33938276689584612, 0.48811486362610729 },
  { -0.70007796204474848, 0.12607435190064856, 0.10920345670656928, 0.71967304389184983 },
  { 0.23497813524012257, -0.27546052385020153, 0.049705514666094575, 0.36546390030887338 },
  { -0.12346836813819584, 0.4610678289399634, 0.13380289694103398, 0.49571281609812484 },
  { -0.14776310557045724, 0.06677351688246401, -0.37702065988232553, 0.41041103287166025 },
  { -0.15934710729874119, 0.31854966711333849, 0.6341484410696564, 0.72733048632211939 },
};
static const Pt c3[] = {  // case 3: 7 particles; the jets are not their sums
  { -0.054625887048179743, 0.017289151193338174, -0.060697599242312467, 0.083469161003133188 },
  { 0.044771088406843886, -0.027879586651158583, -0.016477564678304413, 0.055256057104181758 },
  { -0.079681775887331788, -0.037401968798632557, -0.14272765595335504, 0.16768803312255809 },
  { -0.1118378297948948, -0.041202400642049546, -0.17145075462349432, 0.20880780457843401 },
  { -0.17926737615663749, 0.10051513574901577, -0.13774289138835963, 0.2474129923766209 },
  { 0.033564172351433615, -0.096572669501526986, -0.04680734038884888, 0.11244448085417738 },
  { -0.033619649104621591, 0.14591251574170727, -0.077598692713481923, 0.1686484514213909 },
};
static const Pt c4[] = {  // case 4: the control
  { 20.001999999999999, 0.40400000000000003, 0.40600000000000003, 20.010198799612159 },
  { 10.004, 0.40800000000000003, 0.41200000000000003, 10.020789589648112 },
  { 0.90599999999999992, 15.012, 0.91799999999999993, 15.067305797653407 },
  { 0.40800000000000003, 5.016, 0.42400000000000004, 5.0503956280671716 },
  { 1.2100000000000002, 1.2200000000000002, 12.029999999999999, 12.152094469678879 },
  { 0.97199999999999998, 0.98399999999999999, 8.0359999999999996, 8.1541606557634125 },
  { 0.43400000000000005, 0.44800000000000006, 3.0419999999999998, 3.1052896805290162 },
};
static char alarmText[64]; static size_t alarmLen = 0;

static void handler(int) {
  ssize_t w = write(2, alarmText, alarmLen); (void)w;
  _exit(3);
}

int main(int argc, char* argv[]) {
  int n = (argc == 2 && string(argv[1]).size() == 1) ? argv[1][0] - '0' : 0;
  if (n < 1 || n > 4) {
    cerr << "usage: ./mymain01 N   (N = 1 to 4, one case per run)" << endl;
    return 2;
  }
  const Pt* pts[4] = { c1, c2, c3, c4 };
  const int np[4] = { int(sizeof(c1) / sizeof(Pt)), int(sizeof(c2) / sizeof(Pt)),
                      int(sizeof(c3) / sizeof(Pt)), int(sizeof(c4) / sizeof(Pt)) };

  // The event: massless photons, as in the reproducer.
  Event event; event.init();
  vector<int> idx;
  for (int i = 0; i < np[n - 1]; ++i) {
    const Pt& q = pts[n - 1][i];
    idx.push_back(event.append(22, 1, 0, 0, q.px, q.py, q.pz, q.e, 0.));
  }

  bool reassign = (n != 3);
  ClusterJet cj("Lund", 1, 2, true, reassign);
  cout << "case " << n << ": ClusterJet(\"Lund\", 1, 2, preclustering 1, reassignment "
       << int(reassign) << ").analyze(event, 0., 2.5, 4, 4)" << endl;
  ostringstream msg; msg << "case " << n << ": analyze did not return within 10 s\n";
  alarmLen = msg.str().copy(alarmText, sizeof(alarmText) - 1);
  signal(SIGALRM, handler);
  alarm(10);
  bool ok = cj.analyze(event, 0., 2.5, 4, 4);
  alarm(0);

  cout << "analyze returned " << (ok ? "true" : "false") << ", size() = " << cj.size() << endl;
  for (int j = 0; j < cj.size(); ++j) {
    Vec4 p = cj.p(j);
    cout << "jet " << j << ": mult " << cj.mult(j) << ", px " << p.px() << ", py " << p.py()
         << ", pz " << p.pz() << ", e " << p.e() << endl;
  }

  // Case 3: is each jet the sum of the particles assigned to it?
  if (n == 3 && ok) {
    double big = 0.;
    for (size_t i = 0; i < idx.size(); ++i) big = std::max(big, event[idx[i]].pAbs());
    string why;
    for (int j = 0; j < cj.size() && why.empty(); ++j) {
      int count = 0;
      Vec4 sum;
      for (size_t i = 0; i < idx.size(); ++i)
        if (cj.jetAssignment(idx[i]) == j) { ++count; sum += event[idx[i]].p(); }
      Vec4 p = cj.p(j);
      ostringstream o;
      o << "jet " << j;
      if (count != cj.mult(j)) {
        o << ": mult " << cj.mult(j) << " but " << count << " particles assigned";
        why = o.str();
      } else if (std::fabs(p.px() - sum.px()) > 1e-9 * big || std::fabs(p.py() - sum.py()) > 1e-9 * big
              || std::fabs(p.pz() - sum.pz()) > 1e-9 * big || std::fabs(p.e() - sum.e()) > 1e-9 * big) {
        o << ": momentum differs from the sum of its particles";
        why = o.str();
      }
    }
    cout << "case 3: the jets are " << (why.empty() ? "" : "not ") << "the sums of their particles"
         << (why.empty() ? "" : " (" + why + ")") << endl;
  }
  if (n == 4) return (ok && cj.size() == 4) ? 0 : 1;
  return 0;
}
