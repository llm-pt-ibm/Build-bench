%global debug_package %{nil}
Name:           bpftop-acceptance
Version:        1
Release:        0
Summary:        Acceptance test of bpftop for Build-bench
License:        MIT
Source0:        expected-disturl
BuildRequires:  bpftop

%description
Builds only when the bpftop under test works: bpftop starts (its help) and its libraries load.

%prep
%setup -q -c -T
cp %{SOURCE0} .

%build
# the build under test, not an older one of the distribution
disturl=$(rpm -q --qf '%%{DISTURL}\n' --whatprovides 'bpftop' | head -1)
grep -qxF "$disturl" expected-disturl || { echo "Check failed: bpftop comes from $disturl, not from the build under test"; exit 1; }
for f in /usr/bin/bpftop; do
  if ldd "$f" | grep 'not found'; then echo "Check failed: $f misses libraries"; exit 1; fi
done
bpftop --version | grep -q bpftop || { echo "Check failed: bpftop --version"; exit 1; }
bpftop --help > /dev/null || { echo "Check failed: bpftop --help"; exit 1; }

%install
mkdir -p %{buildroot}%{_datadir}/%{name}
echo passed > %{buildroot}%{_datadir}/%{name}/result

%files
%{_datadir}/%{name}

%changelog
