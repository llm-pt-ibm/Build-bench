%global debug_package %{nil}
Name:           wl-screenrec-acceptance
Version:        1
Release:        0
Summary:        Acceptance test of wl-screenrec for Build-bench
License:        MIT
Source0:        expected-disturl
BuildRequires:  wl-screenrec

%description
Builds only when the wl-screenrec under test works: wl-screenrec starts (its help) and its libraries load.

%prep
%setup -q -c -T
cp %{SOURCE0} .

%build
# the build under test, not an older one of the distribution
disturl=$(rpm -q --qf '%%{DISTURL}\n' --whatprovides 'wl-screenrec' | head -1)
grep -qxF "$disturl" expected-disturl || { echo "Check failed: wl-screenrec comes from $disturl, not from the build under test"; exit 1; }
for f in /usr/bin/wl-screenrec; do
  if ldd "$f" | grep 'not found'; then echo "Check failed: $f misses libraries"; exit 1; fi
done
wl-screenrec --help | grep -qi usage || { echo "Check failed: wl-screenrec --help"; exit 1; }

%install
mkdir -p %{buildroot}%{_datadir}/%{name}
echo passed > %{buildroot}%{_datadir}/%{name}/result

%files
%{_datadir}/%{name}

%changelog
