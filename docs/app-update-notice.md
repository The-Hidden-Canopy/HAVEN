# App-owned update notice

The native topbar update pill is hidden unless a trusted in-process source
supplies a fresh verified publisher-approved published release for this exact
installed product/channel/platform/version scheme and the approved version
is greater. Source composition remains separate. The provider reads only a
local verified snapshot, with an explicit historic-vs-fresh distinction.

The update logic uses the shared THC app-update contract (THC_APP_UPDATE_CONTRACT.md
in the ecosystem manager distribution specification). No self-asserted
verification field, inferred assembly version, network fetch, arbitrary URL,
installer path or executable command is accepted. An explicit user click
revalidates the displayed release metadata and requests the approved THC
manager review; no update or install is executed. Missing provider, stale,
unknown and malformed values keep the pill collapsed. Test coverage is
pure contract and source integration; actual native field verification and
real trusted provider composition are not claimed.
