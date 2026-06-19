# ============================================================
# backend/routers/export.py
# Real-Time Collaboration Whiteboard — Export Endpoints
# ============================================================

import io
import json
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse, StreamingResponse
from PIL import Image, ImageDraw, ImageFont

from backend.services.auth_service import get_optional_user
from backend.services.canvas_service import get_canvas_elements
from backend.services.room_service import get_room_by_id, update_thumbnail
from backend.utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/export", tags=["Export"])

# ── Default canvas dimensions for PNG export ─────────────────
DEFAULT_WIDTH = 1920
DEFAULT_HEIGHT = 1080
BACKGROUND_COLOR = (255, 255, 255)


def _hex_to_rgb(hex_color: str) -> tuple:
    """Convert a hex color string to an RGB tuple."""
    hex_color = hex_color.lstrip("#")
    if len(hex_color) == 6:
        return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
    return (0, 0, 0)


def _render_element_to_image(draw: ImageDraw.ImageDraw, element: Dict[str, Any]) -> None:
    """
    Render a single canvas element onto a Pillow ImageDraw context.

    Args:
        draw: Pillow ImageDraw instance.
        element: Canvas element dict with type, data, etc.
    """
    element_type = element.get("type", "")
    data = element.get("data", {})
    color = _hex_to_rgb(data.get("color", "#000000"))
    stroke_width = max(1, int(data.get("strokeWidth", 2)))
    fill_color = data.get("fillColor", "")

    if element_type == "freehand":
        points = data.get("points", [])
        if len(points) >= 2:
            # Draw connected line segments
            for i in range(len(points) - 1):
                p1 = points[i]
                p2 = points[i + 1]
                x1, y1 = p1.get("x", 0), p1.get("y", 0)
                x2, y2 = p2.get("x", 0), p2.get("y", 0)
                draw.line([(x1, y1), (x2, y2)], fill=color, width=stroke_width)

    elif element_type == "rect":
        x = data.get("x", 0)
        y = data.get("y", 0)
        w = data.get("width", 100)
        h = data.get("height", 100)
        fill = _hex_to_rgb(fill_color) if fill_color else None
        draw.rectangle(
            [(x, y), (x + w, y + h)],
            outline=color,
            fill=fill,
            width=stroke_width,
        )

    elif element_type == "circle":
        cx = data.get("cx", 0)
        cy = data.get("cy", 0)
        rx = data.get("rx", 50)
        ry = data.get("ry", 50)
        fill = _hex_to_rgb(fill_color) if fill_color else None
        draw.ellipse(
            [(cx - rx, cy - ry), (cx + rx, cy + ry)],
            outline=color,
            fill=fill,
            width=stroke_width,
        )

    elif element_type == "line":
        x1 = data.get("x1", 0)
        y1 = data.get("y1", 0)
        x2 = data.get("x2", 100)
        y2 = data.get("y2", 100)
        draw.line([(x1, y1), (x2, y2)], fill=color, width=stroke_width)

    elif element_type == "text":
        x = data.get("x", 0)
        y = data.get("y", 0)
        text_content = data.get("text", "")
        font_size = data.get("fontSize", 16)
        if text_content:
            try:
                font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", font_size)
            except (OSError, IOError):
                try:
                    font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", font_size)
                except (OSError, IOError):
                    font = ImageFont.load_default()
            draw.text((x, y), text_content, fill=color, font=font)


@router.get("/{room_id}")
async def export_board(
    room_id: str,
    format: str = Query("json", regex="^(json|png)$"),
    current_user: Dict[str, Any] = Depends(get_optional_user),
) -> Any:
    """
    Export the whiteboard as JSON (full element data) or PNG (server-side rendered).

    Args:
        room_id: The room to export.
        format: "json" or "png".
    """
    room = await get_room_by_id(room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")

    # Private room access check
    if not room.get("is_public", True) and current_user is None:
        raise HTTPException(status_code=403, detail="Authentication required for private rooms")

    elements = await get_canvas_elements(room_id)

    if format == "json":
        return JSONResponse(
            content={
                "room_id": room_id,
                "room_name": room.get("name", ""),
                "element_count": len(elements),
                "elements": elements,
            },
            headers={
                "Content-Disposition": f'attachment; filename="{room_id}_export.json"',
            },
        )

    elif format == "png":
        # Render all elements to a Pillow image
        image = Image.new("RGB", (DEFAULT_WIDTH, DEFAULT_HEIGHT), BACKGROUND_COLOR)
        draw = ImageDraw.Draw(image)

        for element in elements:
            if not element.get("is_deleted", False):
                _render_element_to_image(draw, element)

        # Write to buffer
        buffer = io.BytesIO()
        image.save(buffer, format="PNG", optimize=True)
        buffer.seek(0)

        logger.info(f"PNG export for room {room_id}: {len(elements)} elements")

        return StreamingResponse(
            buffer,
            media_type="image/png",
            headers={
                "Content-Disposition": f'attachment; filename="{room_id}_export.png"',
            },
        )
