"""Run exact canonical replay and one-byte refusal on the originating ZIP."""
import json
from pathlib import Path
import sys
from audit_dev_metro_seam import audit


def main():
    raw = Path(sys.argv[1]).read_bytes()
    expected = json.loads(Path(__file__).with_name("dev-metro-seam-rejected.json").read_text())
    actual = audit(raw)
    assert json.loads(json.dumps(actual)) == expected, "canonical receipt differs"
    assert actual["status"] == "REJECTED_NO_ADMITTED_METRO"
    assert not actual["runtime_admitted"] and not actual["geometry_emitted"]
    assert actual["surface_proposal"]["wet_or_flood_source_samples"] > 0
    assert actual["straight_tunnel_diagnostic_only"]["sample_overburden_cm"][0] < 0
    assert all(r["zone_housed_and_trip_counts"] is None for r in actual["catchments"])
    try:
        audit(raw[:-1] + bytes([raw[-1] ^ 1]))
    except ValueError as exc:
        assert "SHA256 mismatch" in str(exc)
    else:
        raise AssertionError("altered archive was admitted")
    print("PASS exact real receipt, distinct scope, and tamper control")


if __name__ == "__main__":
    main()
