%global debug_package %{nil}
Name:           fstl-acceptance
Version:        1
Release:        0
Summary:        Acceptance test of fstl for Build-bench
License:        MIT
Source0:        expected-disturl
BuildRequires:  fstl

%description
Builds only when the fstl under test works: fstl and its libraries load.

%prep
%setup -q -c -T
cp %{SOURCE0} .

%build
# the build under test, not an older one of the distribution
disturl=$(rpm -q --qf '%%{DISTURL}\n' --whatprovides 'fstl' | head -1)
grep -qxF "$disturl" expected-disturl || { echo "Check failed: fstl comes from $disturl, not from the build under test"; exit 1; }
for f in /usr/bin/fstl; do
  if ldd "$f" | grep 'not found'; then echo "Check failed: $f misses libraries"; exit 1; fi
done

%install
mkdir -p %{buildroot}%{_datadir}/%{name}
echo passed > %{buildroot}%{_datadir}/%{name}/result

%files
%{_datadir}/%{name}

%changelog
