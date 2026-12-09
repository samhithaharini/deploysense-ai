import base64
import io
from PIL import Image, ImageStat

from app.schemas import ProctorFrameResponse
from app.services.llm_client import llm_client


async def analyze_proctor_frame(image_base64: str) -> ProctorFrameResponse:
    """
    Analyze a live webcam frame for exam proctoring:
    - Verifies frame is valid & camera is not covered/dark using Pillow.
    - When Gemini/OpenAI Vision key is configured, detects:
      * Exact person count (must be 1 person only)
      * Mobile phones / smartphones
      * AirPods / earbuds / headphones
    """
    cleaned_b64 = image_base64.split(",", 1)[-1].strip()
    if not cleaned_b64:
        return ProctorFrameResponse(
            proctor_engine="local_liveness",
            person_count=0,
            no_person_detected=True,
            camera_covered=True,
            violations=["Empty webcam frame received."],
            integrity_penalty=10,
            status="VIOLATION",
        )

    try:
        raw_bytes = base64.b64decode(cleaned_b64, validate=True)
        img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    except Exception:
        return ProctorFrameResponse(
            proctor_engine="local_liveness",
            person_count=0,
            camera_covered=True,
            violations=["Invalid webcam image frame."],
            integrity_penalty=5,
            status="WARNING",
        )

    # Pixel brightness & variance check (catches covered/black/blank cameras immediately)
    gray = img.convert("L")
    stat = ImageStat.Stat(gray)
    mean_brightness = stat.mean[0]
    stddev = stat.stddev[0]

    if mean_brightness < 12.0 or stddev < 4.0:
        return ProctorFrameResponse(
            proctor_engine="local_liveness",
            person_count=0,
            no_person_detected=True,
            camera_covered=True,
            violations=["Camera appears covered, dark, or obstructed. Keep your face clearly visible."],
            integrity_penalty=12,
            status="VIOLATION",
        )

    vision_result = await llm_client.complete_vision_json(
        system_prompt=(
            "You are a strict online exam proctoring vision system. Inspect the webcam image carefully and return JSON with keys:\n"
            "- person_count (integer: exact number of people visible)\n"
            "- phone_detected (boolean: true if any mobile phone/smartphone is visible)\n"
            "- earbuds_or_airpods_detected (boolean: true if AirPods, earbuds, or headphones are visible)\n"
            "- notes (short string describing what is visible)"
        ),
        user_prompt="Verify that ONLY 1 candidate is present, and NO mobile phone and NO AirPods/earbuds/headphones are visible.",
        image_base64=cleaned_b64,
        mime_type="image/jpeg",
    )

    if vision_result is not None:
        person_count = int(vision_result.get("person_count", 1))
        phone = bool(vision_result.get("phone_detected", False))
        earbuds = bool(vision_result.get("earbuds_or_airpods_detected", False))
        multi_people = person_count > 1
        no_person = person_count == 0

        violations: list[str] = []
        penalty = 0
        if no_person:
            violations.append("No candidate visible in front of camera.")
            penalty += 15
        if multi_people:
            violations.append(f"Multiple people detected ({person_count}). Only 1 person is allowed.")
            penalty += 25
        if phone:
            violations.append("Mobile phone detected in camera frame.")
            penalty += 25
        if earbuds:
            violations.append("AirPods / earphones / headphones detected.")
            penalty += 20

        status = "VIOLATION" if violations else "CLEAR"
        return ProctorFrameResponse(
            proctor_engine="gemini_vision",
            person_count=person_count,
            multiple_people_detected=multi_people,
            no_person_detected=no_person,
            phone_detected=phone,
            earbuds_or_airpods_detected=earbuds,
            camera_covered=False,
            violations=violations,
            integrity_penalty=penalty,
            status=status,
        )

    # Local liveness fallback when no Vision API key is set
    return ProctorFrameResponse(
        proctor_engine="local_liveness",
        person_count=1,
        multiple_people_detected=False,
        no_person_detected=False,
        phone_detected=False,
        earbuds_or_airpods_detected=False,
        camera_covered=False,
        violations=[],
        integrity_penalty=0,
        status="CLEAR",
    )
