import pdfplumber
import pandas as pd
import re
from .base_parser import BaseParser

class KotakParser(BaseParser):

    def parse(self):

        transactions = []
        previous_balance = None

        amount_pattern = r"-?\d{1,3}(?:,\d{2,3})*(?:\.\d{2})"
        txn_start_pattern = r"^(\d+)\s+(\d{2}\s+[A-Za-z]{3}\s+\d{4})\s+(.*)"

        with pdfplumber.open(self.pdf_path) as pdf:
            full_text = ""
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    full_text += text + "\n"

        if "Account Summary" in full_text:
            full_text = full_text.split("Account Summary")[0]

        lines = full_text.split("\n")
        current_txn = None

        for line in lines:

            line = line.strip()
            if not line:
                continue

            if any(skip in line for skip in [
                "Statement Generated",
                "Current Account Transactions",
                "# Date Description",
                "Account Statement",
                "KRISHNA CONSTRUCTION",
                "Account No."
            ]):
                continue

            if "Opening Balance" in line:
                match = re.search(amount_pattern, line)
                if match:
                    opening_balance = match.group(0)
                    previous_balance = float(opening_balance.replace(",", ""))
                    transactions.append([
                        "",
                        "Opening Balance",
                        "",
                        "",
                        "",
                        opening_balance
                    ])
                continue

            match = re.match(txn_start_pattern, line)
            if match:

                if current_txn:
                    transactions.append(current_txn)

                date = match.group(2)
                rest = match.group(3)

                amounts = re.findall(amount_pattern, rest)

                withdrawal = ""
                deposit = ""
                balance = ""

                if len(amounts) >= 2:
                    txn_amount_str = amounts[-2]
                    balance = amounts[-1]

                    txn_amount = float(txn_amount_str.replace(",", ""))
                    current_balance = float(balance.replace(",", ""))

                    if previous_balance is not None:
                        if round(previous_balance - txn_amount, 2) == round(current_balance, 2):
                            withdrawal = txn_amount_str
                        elif round(previous_balance + txn_amount, 2) == round(current_balance, 2):
                            deposit = txn_amount_str

                    previous_balance = current_balance

                    for amt in amounts:
                        rest = rest.replace(amt, "")

                ref_match = re.search(r"(UPI-\d+|IMPS-\d+|NEFTINW-\d+|MB-\d+|TBMS-\d+)", rest)
                ref_no = ref_match.group(0) if ref_match else ""

                if not ref_no:
                    tokens = rest.split()
                    for token in tokens:
                        if token.isdigit() and len(token) >= 3:
                            if token not in amounts:
                                ref_no = token
                                break

                if ref_no:
                    rest = rest.replace(ref_no, "")

                description = rest.strip()

                current_txn = [
                    date,
                    description,
                    ref_no,
                    withdrawal,
                    deposit,
                    balance
                ]

            else:
                if current_txn:
                    current_txn[1] += " " + line.strip()

        if current_txn:
            transactions.append(current_txn)

        df = pd.DataFrame(transactions, columns=[
            "Date",
            "Description",
            "Chq/Ref No",
            "Withdrawal (Dr.)",
            "Deposit (Cr.)",
            "Balance"
        ])

        return df