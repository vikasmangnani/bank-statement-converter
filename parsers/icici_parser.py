import pdfplumber
import pandas as pd
import re
from .base_parser import BaseParser


class ICICIParser(BaseParser):

    def is_header_line(self, line):

        lower = line.lower()

        header_keywords = [
            "transaction withdrawal deposit balance",
            "s no.",
            "cheque number",
            "transaction remarks",
            "date amount",
            "amount (inr)",
            "www.icici",
            "dial your bank",
            "please call",
            "never share"
        ]

        for keyword in header_keywords:
            if keyword in lower:
                return True

        return False


    def parse(self):

        transactions = []
        previous_balance = None

        txn_pattern = r"^(\d+)\s+(\d{2}\.\d{2}\.\d{4})\s+(.*)$"

        all_lines = []

        with pdfplumber.open(self.pdf_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    page_lines = [l.strip() for l in text.split("\n") if l.strip()]
                    all_lines.extend(page_lines)

        # Stop completely at legends block
        final_lines = []
        for line in all_lines:
            if "legends for transactions" in line.lower():
                break
            final_lines.append(line)

        lines = final_lines

        i = 0
        while i < len(lines):

            match = re.match(txn_pattern, lines[i])

            if match:

                date = match.group(2)
                rest = match.group(3)

                parts = rest.split()
                txn_amount_str = parts[-2]
                balance_str = parts[-1]

                inline_desc = " ".join(parts[:-2]).strip()

                txn_amount = float(txn_amount_str.replace(",", ""))
                current_balance = float(balance_str.replace(",", ""))

                withdrawal = ""
                deposit = ""

                if previous_balance is not None:
                    if current_balance > previous_balance:
                        deposit = txn_amount_str
                    elif current_balance < previous_balance:
                        withdrawal = txn_amount_str
                else:
                    withdrawal = txn_amount_str

                previous_balance = current_balance

                description_lines = []

                if inline_desc:
                    description_lines.append(inline_desc)

                # BEFORE
                if i > 0:
                    prev_line = lines[i-1]
                    if not re.match(txn_pattern, prev_line):
                        if not self.is_header_line(prev_line):
                            description_lines.append(prev_line)

                # AFTER with numeric carry-back fix
                j = i + 1
                while j < len(lines) - 1:

                    # numeric-only line before next txn → belongs to current
                    if re.match(r"^\d+$", lines[j]) and re.match(txn_pattern, lines[j+1]):
                        description_lines.append(lines[j])
                        j += 1
                        break

                    if re.match(txn_pattern, lines[j]):
                        break

                    if re.match(txn_pattern, lines[j+1]):
                        break

                    if not self.is_header_line(lines[j]):
                        description_lines.append(lines[j])

                    j += 1

                # Clean inline legend contamination
                clean_desc_parts = []
                for part in description_lines:
                    lower_part = part.lower()
                    if "sincerly" in lower_part:
                        part = part[:lower_part.index("sincerly")]
                    if "legends for transactions" in lower_part:
                        part = part[:lower_part.index("legends for transactions")]
                    clean_desc_parts.append(part.strip())

                description = " ".join(clean_desc_parts).strip()

                transactions.append([
                    date,
                    description,
                    "",
                    withdrawal,
                    deposit,
                    balance_str
                ])

                i = j
                continue

            i += 1

        df = pd.DataFrame(transactions, columns=[
            "Date",
            "Description",
            "Chq/Ref No",
            "Withdrawal (Dr.)",
            "Deposit (Cr.)",
            "Balance"
        ])

        return df