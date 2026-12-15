from app.module1.extractor import apply_correction, extract_process

SAMPLE = (
    "When an invoice arrives, the AP clerk checks it against the purchase order. "
    "If the amounts match, the manager approves it. "
    "Then finance schedules payment. "
    "If the receipt is missing, the invoice goes back to the vendor."
)


def test_extracts_trigger_steps_and_exception():
    model = extract_process(SAMPLE, "Invoice approval")
    assert model["title"] == "Invoice approval"
    assert "invoice arrives" in model["trigger"].lower()
    assert len(model["steps"]) >= 2
    assert any(step["decision"] for step in model["steps"])
    assert model["exceptions"]
    assert "Manager" in model["roles"]


def test_rename_step():
    model = extract_process(SAMPLE, "Invoice approval")
    updated, message, ok = apply_correction(model, "rename step 1 to Receive the invoice")
    assert ok is True
    assert updated["steps"][0]["text"] == "Receive the invoice"
    assert message


def test_add_and_remove_step():
    model = extract_process(SAMPLE, "Invoice approval")
    before = len(model["steps"])
    updated, _, ok = apply_correction(model, "add step after step 1: Clerk logs the invoice")
    assert ok and len(updated["steps"]) == before + 1
    removed, _, ok = apply_correction(updated, "remove step 2")
    assert ok and len(removed["steps"]) == before


def test_unknown_correction_does_not_mutate():
    model = extract_process(SAMPLE, "Invoice approval")
    before = [s["text"] for s in model["steps"]]
    updated, message, ok = apply_correction(model, "make it better")
    assert ok is False
    assert [s["text"] for s in updated["steps"]] == before
    assert "rename step" in message.lower()


def test_add_exception_and_set_trigger():
    model = extract_process(SAMPLE, "Invoice approval")
    updated, _, ok = apply_correction(model, "add exception when the amount is wrong")
    assert ok and any("amount is wrong" in e["when"] for e in updated["exceptions"])
    updated, _, ok = apply_correction(updated, "set trigger to A supplier invoice arrives")
    assert ok and updated["trigger"] == "A supplier invoice arrives"


def test_clean_input_removes_fillers_and_typos():
    from app.module1.extractor import clean_input
    cleaned = clean_input("and where the process works is that when a patient visits the doctor the patients has a defination")
    assert cleaned.lower().startswith("when a patient")
    assert "patient has" in cleaned
    assert "definition" in cleaned
    assert "where the process works" not in cleaned.lower()


def test_guided_model_one_line_per_step():
    from app.module1.extractor import guided_model
    model = guided_model(
        "MTO review",
        "A patient visits the doctor",
        "Physician raises a requisition\nMTO books an appointment\nPatient undergoes evaluation",
        decisions_text="Does the condition affect driving?",
        exceptions_text="If the patient does not attend, close the request",
    )
    assert len(model["steps"]) == 3
    assert model["steps"][0]["text"] == "Physician raises a requisition"
    assert model["exceptions"]
