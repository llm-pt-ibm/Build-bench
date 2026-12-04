%global debug_package %{nil}
Name:           solarus-quest-editor-acceptance
Version:        1
Release:        0
Summary:        Acceptance test of solarus-quest-editor for Build-bench
License:        MIT
Source0:        expected-disturl
BuildRequires:  solarus-quest-editor

%description
Builds only when the solarus-quest-editor under test works: solarus-quest-editor and its libraries load.

%prep
%setup -q -c -T
cp %{SOURCE0} .

%build
# the build under test, not an older one of the distribution
disturl=$(rpm -q --qf '%%{DISTURL}\n' --whatprovides 'solarus-quest-editor' | head -1)
grep -qxF "$disturl" expected-disturl || { echo "Check failed: solarus-quest-editor comes from $disturl, not from the build under test"; exit 1; }
for f in /usr/bin/solarus-quest-editor; do
  if ldd "$f" | grep 'not found'; then echo "Check failed: $f misses libraries"; exit 1; fi
done

%install
mkdir -p %{buildroot}%{_datadir}/%{name}
echo passed > %{buildroot}%{_datadir}/%{name}/result

%files
%{_datadir}/%{name}

%changelog
