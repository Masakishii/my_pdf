import os

try:
    import ezdxf
    from ezdxf.addons.drawing import matplotlib as dxf_matplotlib
    from ezdxf.addons.drawing import RenderContext, Frontend
    import matplotlib.pyplot as plt
    HAS_EZDXF = True
except ImportError:
    HAS_EZDXF = False

from PySide6.QtWidgets import QGraphicsLineItem, QGraphicsRectItem, QGraphicsEllipseItem, QGraphicsPathItem
from PySide6.QtCore import QPointF

class CadConverter:
    @staticmethod
    def is_available():
        return HAS_EZDXF

    @staticmethod
    def convert_dxf_to_pdf(dxf_path, pdf_path):
        if not HAS_EZDXF:
            raise ImportError("ezdxf または matplotlib がインストールされていません。")
        try:
            doc = ezdxf.readfile(dxf_path)
            msp = doc.modelspace()
            fig = plt.figure(figsize=(11.69, 8.27)) 
            ax = fig.add_axes([0, 0, 1, 1])
            ctx = RenderContext(doc)
            out = dxf_matplotlib.MatplotlibBackend(ax)
            Frontend(ctx, out).draw_layout(msp, finalize=True)
            fig.savefig(pdf_path, dpi=300, bbox_inches='tight')
            plt.close(fig)
            return True
        except Exception:
            return False

    @staticmethod
    def export_to_dxf(scene, export_path):
        """現在のキャンバスをDXF形式として保存出力"""
        if not HAS_EZDXF:
            raise ImportError("ezdxf がインストールされていません。")
        try:
            doc = ezdxf.new("R2010")
            msp = doc.modelspace()
            
            for item in scene.items():
                if item.zValue() == -1 or getattr(item, '_is_guide', False):
                    continue # 背景PDFやガイドラインは除外
                
                pos = item.pos()
                if isinstance(item, QGraphicsLineItem):
                    l = item.line()
                    msp.add_line((l.x1()+pos.x(), -(l.y1()+pos.y())), (l.x2()+pos.x(), -(l.y2()+pos.y())))
                elif isinstance(item, QGraphicsRectItem):
                    r = item.rect()
                    pts = [
                        (r.left()+pos.x(), -(r.top()+pos.y())), (r.right()+pos.x(), -(r.top()+pos.y())),
                        (r.right()+pos.x(), -(r.bottom()+pos.y())), (r.left()+pos.x(), -(r.bottom()+pos.y()))
                    ]
                    msp.add_lwpolyline(pts, close=True)
                elif isinstance(item, QGraphicsEllipseItem):
                    r = item.rect()
                    cx, cy = r.center().x() + pos.x(), -(r.center().y() + pos.y())
                    msp.add_ellipse((cx, cy), major_axis=(r.width()/2, 0), ratio=r.height()/r.width())
                    
            doc.saveas(export_path)
            return True
        except Exception as e:
            print(f"DXF Export Error: {e}")
            return False