"""Vector renderer: draws a laid-out box with Matplotlib and saves SVG, PDF, EPS, PNG or GIF."""
import io
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch, Rectangle
from matplotlib.path import Path as MPath
from matplotlib.textpath import TextPath
from matplotlib.transforms import Affine2D
from .layout import FONTS, render_tree


def draw_box(ax, box, x0=0.0, y0=0.0, scale=1.0):
    for op in box.ops:
        t = op[0]
        if t == "glyph":
            _, x, y, ch, size, font, color, flip = op
            tp = TextPath((0, 0), ch, size=size, prop=FONTS[font])
            tr = Affine2D()
            if flip:
                ext = tp.get_extents()
                tr = tr.scale(-1, 1).translate(ext.x0 + ext.x1, 0)
            tr = tr.translate(x, y).scale(scale).translate(x0, y0)
            ax.add_patch(PathPatch(tr.transform_path(tp), lw=0, fc=color, ec="none"))
        elif t == "rule":
            _, x, y, w, h, color = op
            ax.add_patch(Rectangle((x0 + x * scale, y0 + y * scale), w * scale, h * scale, lw=0, fc=color))
        elif t == "rect":
            _, x, y, w, h, lw, ec, fc, dash, round_ = op
            kw = dict(lw=lw * scale, ec=ec, fc=fc)
            if dash:
                kw["ls"] = (0, dash)
            if round_:
                from matplotlib.patches import Ellipse
                ax.add_patch(Ellipse((x0 + (x + w / 2) * scale, y0 + (y + h / 2) * scale), w * scale, h * scale, lw=0, fc=fc))
            else:
                ax.add_patch(Rectangle((x0 + x * scale, y0 + y * scale), w * scale, h * scale, **kw))
        elif t == "line":
            _, xa, ya, xb, yb, lw, color, dash = op
            kw = dict(lw=lw * scale, color=color, solid_capstyle="round")
            if dash:
                kw["ls"] = (0, dash)
            ax.plot([x0 + xa * scale, x0 + xb * scale], [y0 + ya * scale, y0 + yb * scale], **kw)
        elif t == "path":
            _, verts, codes, lw, color, dash = op
            p = MPath([(x0 + x * scale, y0 + y * scale) for x, y in verts], codes)
            kw = dict(lw=lw * scale, ec=color, fc="none", capstyle="round", joinstyle="round")
            if dash:
                kw["ls"] = (0, dash)
            ax.add_patch(PathPatch(p, **kw))


def figure_for(box, margin=6.0, dpi=300):
    w, h = box.w + 2 * margin, box.a + box.d + 2 * margin
    fig = plt.figure(figsize=(w / 72, h / 72), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(-margin, box.w + margin)
    ax.set_ylim(-box.d - margin, box.a + margin)
    ax.set_aspect("equal")
    ax.axis("off")
    draw_box(ax, box)
    return fig


def export_image(root, filename, size=24.0, **kw):
    """Write SVG, PDF, EPS, PNG or GIF according to the file extension."""
    box = render_tree(root, size=size, **kw)
    fig = figure_for(box)
    ext = filename.rsplit(".", 1)[-1].lower()
    if ext == "gif":
        from PIL import Image
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=300, transparent=False, facecolor="white")
        Image.open(buf).convert("P", palette=Image.ADAPTIVE).save(filename)
    else:
        fig.savefig(filename, format=ext, dpi=300, facecolor="white")
    plt.close(fig)
    return box
