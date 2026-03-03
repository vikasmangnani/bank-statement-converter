class BaseParser:
    def __init__(self, pdf_path):
        self.pdf_path = pdf_path

    def parse(self):
        raise NotImplementedError("Each bank must implement its own parser.")