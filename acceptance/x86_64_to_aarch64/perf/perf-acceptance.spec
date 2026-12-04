%global debug_package %{nil}
Name:           perf-acceptance
Version:        1
Release:        0
Summary:        Acceptance test of perf for Build-bench
License:        MIT
Source0:        expected-disturl
BuildRequires:  perf

%description
Builds only when the perf under test works: perf runs a benchmark that needs no hardware counters and its libraries load.

%prep
%setup -q -c -T
cp %{SOURCE0} .

%build
# the build under test, not an older one of the distribution
disturl=$(rpm -q --qf '%%{DISTURL}\n' --whatprovides 'perf' | head -1)
grep -qxF "$disturl" expected-disturl || { echo "Check failed: perf comes from $disturl, not from the build under test"; exit 1; }
for f in /usr/bin/perf; do
  if ldd "$f" | grep 'not found'; then echo "Check failed: $f misses libraries"; exit 1; fi
done
perf version | grep -q 'perf version' || { echo "Check failed: perf version"; exit 1; }
perf bench sched pipe -l 1000 > bench.txt 2>&1 || { cat bench.txt; echo "Check failed: perf bench sched pipe"; exit 1; }
grep -q 'Total time' bench.txt || { cat bench.txt; echo "Check failed: perf bench printed no total time"; exit 1; }

%install
mkdir -p %{buildroot}%{_datadir}/%{name}
echo passed > %{buildroot}%{_datadir}/%{name}/result

%files
%{_datadir}/%{name}

%changelog
