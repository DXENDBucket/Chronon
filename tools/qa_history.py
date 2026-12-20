"""Two older manifests pin a verifier as well as the experiment. Keep both revisions explicit."""
from qa_pointer import sources_match

# (archived verifier, same verifier with the launcher's provenance check).
VERSIONS={
    "tools/client221_report.py":(
        "4881599f3123326ff2d89830f127723a9a9e4d46630ef1de3c8d5f9d7e413bce",
        "570c2084fadfbd40c2ed373bf84cfb57dd5b8319771bb7b4786cb7fcc2b287ad"),
    "tools/epoch203_report.py":(
        "3328ad476337f36ff6281b6aa9a95f4c18eb8478f83321da3df6e26c3928163a",
        "6899f73a5175ebe861f35406b98b0df42067cc8dc99f10fb6153de5dbcd3f904"),
}


def report_matches(recorded,current,report):
    if current==recorded:return True
    if (recorded.get(report),current.get(report))!=VERSIONS[report]:return False
    def other(files):return {k:v for k,v in files.items() if k!=report}
    return sources_match(other(recorded),other(current))
