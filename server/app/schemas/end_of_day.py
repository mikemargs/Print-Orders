from decimal import Decimal
from typing import Annotated, Self

from pydantic import Field, model_validator

from .assets import StrictBody

Count = Annotated[int, Field(strict=True, ge=0, le=1_000_000_000)]
Money = Annotated[Decimal, Field(ge=0, le=Decimal('999999999.99'), max_digits=11, decimal_places=2, allow_inf_nan=False)]
ThreeRegisterTotal = Annotated[Decimal, Field(ge=0, le=Decimal('2999999999.97'), max_digits=12, decimal_places=2, allow_inf_nan=False)]
CombinedDepositTotal = Annotated[Decimal, Field(ge=0, le=Decimal('5999999999.94'), max_digits=12, decimal_places=2, allow_inf_nan=False)]
Initials = Annotated[str, Field(max_length=20)]


def _sum_money(values: list[Decimal | None]) -> Decimal | None:
    amounts = [value for value in values if value is not None]
    return sum(amounts, Decimal('0.00')).quantize(Decimal('0.01')) if amounts else None


class DayTotals(StrictBody):
    mon_fri: Count | None = None
    sat: Count | None = None
    sun: Count | None = None


class CMSTotals(StrictBody):
    ups_ground: DayTotals = Field(default_factory=DayTotals)
    ups_air: DayTotals = Field(default_factory=DayTotals)
    ups_three_day: DayTotals = Field(default_factory=DayTotals)
    ups_dropoffs: DayTotals = Field(default_factory=DayTotals)
    amazon_consolidated: DayTotals = Field(default_factory=DayTotals)
    high_values: DayTotals = Field(default_factory=DayTotals)
    post_office: DayTotals = Field(default_factory=DayTotals)


class PackageTotals(StrictBody):
    ups: DayTotals = Field(default_factory=DayTotals)
    amazon: DayTotals = Field(default_factory=DayTotals)
    post_office: DayTotals = Field(default_factory=DayTotals)
    fed_ex: DayTotals = Field(default_factory=DayTotals)
    other: DayTotals = Field(default_factory=DayTotals)


class TaskInitials(StrictBody):
    garbage_removal: Initials = ''
    sanitize_counters: Initials = ''
    air_tracking_am: Initials = ''
    air_tracking_pm: Initials = ''
    access_point_returns: Initials = ''
    clean_floors: Initials = ''
    amazon_bags: Initials = ''
    rfid_printers: Initials = ''
    retail_rack: Initials = ''


class SupplyLine(StrictBody):
    item: str = Field(default='', max_length=200)
    quantity: str = Field(default='', max_length=120)


class RegisterDeposit(StrictBody):
    cash: Money | None = None
    checks: Money | None = None


class DepositTotals(RegisterDeposit):
    cash: ThreeRegisterTotal | None = None
    checks: ThreeRegisterTotal | None = None
    total: CombinedDepositTotal | None = None


class AdditionalItems(StrictBody):
    cash_bags: Count | None = None
    coin_bags: Count | None = None
    stamp_books: Count | None = None
    mailbox_notices: Count | None = None


class SalesTotals(StrictBody):
    register_1: Money | None = None
    register_2: Money | None = None
    register_3: Money | None = None
    final_total: ThreeRegisterTotal | None = None


class EndOfDayData(StrictBody):
    cms: CMSTotals = Field(default_factory=CMSTotals)
    packages: PackageTotals = Field(default_factory=PackageTotals)
    tasks: TaskInitials = Field(default_factory=TaskInitials)
    supplies: list[SupplyLine] = Field(default_factory=lambda: [SupplyLine() for _ in range(4)], min_length=4, max_length=4)
    register_deposits: list[RegisterDeposit] = Field(default_factory=lambda: [RegisterDeposit() for _ in range(3)], min_length=3, max_length=3)
    deposit: DepositTotals = Field(default_factory=DepositTotals)
    person_responsible: str = Field(default='', max_length=120)
    additional: AdditionalItems = Field(default_factory=AdditionalItems)
    sales: SalesTotals = Field(default_factory=SalesTotals)

    @model_validator(mode='after')
    def calculate_register_totals(self) -> Self:
        self.deposit.cash = _sum_money([register.cash for register in self.register_deposits])
        self.deposit.checks = _sum_money([register.checks for register in self.register_deposits])
        self.deposit.total = _sum_money([self.deposit.cash, self.deposit.checks])
        self.sales.final_total = _sum_money([self.sales.register_1, self.sales.register_2, self.sales.register_3])
        return self


class EndOfDaySave(StrictBody):
    version: int = Field(strict=True, ge=0)
    data: EndOfDayData
