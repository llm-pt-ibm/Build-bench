%global debug_package %{nil}
Name:           cxref-acceptance
Version:        1
Release:        0
Summary:        Acceptance test of cxref for Build-bench
License:        MIT
Source0:        expected-disturl
BuildRequires:  cxref

%description
Builds only when the cxref under test works: cxref cross-references a small C program and its libraries load.

%prep
%setup -q -c -T
cp %{SOURCE0} .

%build
# the build under test, not an older one of the distribution
disturl=$(rpm -q --qf '%%{DISTURL}\n' --whatprovides 'cxref' | head -1)
grep -qxF "$disturl" expected-disturl || { echo "Check failed: cxref comes from $disturl, not from the build under test"; exit 1; }
for f in /usr/bin/cxref; do
  if ldd "$f" | grep 'not found'; then echo "Check failed: $f misses libraries"; exit 1; fi
done
cat > hello.c <<'C'
int twice(int x) { return 2 * x; }
int main(void) { return twice(0); }
C
cxref -raw hello.c > xref.txt 2>&1 || { cat xref.txt; echo "Check failed: cxref -raw hello.c"; exit 1; }
grep -q twice xref.txt || { cat xref.txt; echo "Check failed: cxref did not find the function twice"; exit 1; }

%install
mkdir -p %{buildroot}%{_datadir}/%{name}
echo passed > %{buildroot}%{_datadir}/%{name}/result

%files
%{_datadir}/%{name}

%changelog
