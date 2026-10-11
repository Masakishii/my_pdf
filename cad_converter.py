import os

try:
    import ezdxf
    from ezdxf.addons.drawing import matplotlib as dxf_matplotlib
    from ezdxf.addons.drawing import RenderContext, Frontend
    import matplotlib.pyplot as plt
    HAS_EZDXF = True
except ImportError:
    HAS_EZDXF = False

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
            
            # A4横サイズ相当で出力
            fig = plt.figure(figsize=(11.69, 8.27)) 
            ax = fig.add_axes([0, 0, 1, 1])
            ctx = RenderContext(doc)
            out = dxf_matplotlib.MatplotlibBackend(ax)
            
            Frontend(ctx, out).draw_layout(msp, finalize=True)
            
            fig.savefig(pdf_path, dpi=300, bbox_inches='tight')
            plt.close(fig)
            return True
        except Exception as e:
            import traceback
            traceback.print_exc()
            return False