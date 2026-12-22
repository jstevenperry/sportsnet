"""Transport adapters shared by sport-specific route families."""

from collections.abc import Mapping
from types import NoneType, UnionType
from typing import Annotated, Literal, Union, get_args, get_origin
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from sportsneurd.api.common import unknown_query_parameters
from sportsneurd.application.dependencies import ApplicationDependencies
from sportsneurd.application.network_summary import summarize_networks
from sportsneurd.application.training import TrainingRequest
from sportsneurd.config import AppSettings
from sportsneurd.domain.errors import NotFoundError, ValidationError
from sportsneurd.domain.schemas import SportSchema

# Allowed values for enumerated request fields. Each set is also the dropdown
# choice list in the metadata route. Keep them in step with the adapters that
# implement them (keras_backend, preprocessing, layouts).
NormalizerName = Literal[
    "NORMALIZER_STANDARDIZE",
    "NORMALIZER_ZERO_TO_ONE",
    "NORMALIZER_NEGATIVE_ONE_TO_ONE",
]
ActivationName = Literal[
    "ELU",
    "GELU",
    "HARDSIGMOID",
    "HARDTANH",
    "IDENTITY",
    "LEAKYRELU",
    "MISH",
    "RELU",
    "RELU6",
    "SELU",
    "SIGMOID",
    "SOFTMAX",
    "SOFTPLUS",
    "SOFTSIGN",
    "SWISH",
    "TANH",
]
OutputActivationName = Literal["SOFTMAX"]
LossName = Literal["SPARSE_MCXENT"]
OptimizerName = Literal[
    "ADA_DELTA",
    "ADA_GRAD",
    "ADAM",
    "ADA_MAX",
    "AMS_GRAD",
    "NADAM",
    "RMS_PROP",
    "SGD",
]
InitializerName = Literal[
    "LECUN_NORMAL",
    "LECUN_UNIFORM",
    "NORMAL",
    "ONES",
    "RELU",
    "RELU_UNIFORM",
    "UNIFORM",
    "XAVIER",
    "XAVIER_UNIFORM",
    "ZERO",
]
StructureAlgorithmName = Literal[
    "HOUR_GLASS",
    "TAPERED_TREE",
    "USER_DEFINED",
    "USER_DEFINED_RAND",
]


class TrainingRequestDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    years_to_train: list[int] = Field(alias="yearsToTrainNetwork", min_length=1)
    years_to_evaluate: list[int] = Field(alias="yearsToEvaluateNetwork", min_length=1)
    network_structure_algorithm: StructureAlgorithmName = Field(
        alias="networkStructureAlgorithm"
    )
    network_layout: str | None = Field(default=None, alias="networkLayout")
    number_of_hidden_layers: int | None = Field(
        default=11, alias="numberOfHiddenLayers"
    )
    max_epochs: int = Field(default=1000, alias="maxNumberOfTrainingEpochs", gt=0)
    evaluation_interval: int = Field(default=1, alias="networkEvaluationIndex", gt=0)
    reporting_interval: int | None = Field(
        default=None, alias="reportingInterval", gt=0
    )
    max_network_error: float = Field(default=0.02, alias="maxNetworkError", ge=0, le=1)
    network_performance_threshold: float | None = Field(
        default=51, alias="networkPerformanceThreshold"
    )
    normalizer: NormalizerName = "NORMALIZER_STANDARDIZE"
    activation: ActivationName = Field(default="RELU", alias="activationFunction")
    output_activation: OutputActivationName = Field(
        default="SOFTMAX", alias="outputLayerActivation"
    )
    loss: LossName | None = Field(default=None, alias="outputLayerLossFunction")
    general_loss: LossName | None = Field(default=None, alias="lossFunction")
    optimizer: OptimizerName = Field(default="ADAM", alias="updater")
    initializer: InitializerName = Field(default="XAVIER_UNIFORM", alias="weightInit")
    learning_rate: float = Field(default=0.001, alias="learningRuleLearningRate", gt=0)
    l2: float = Field(default=0.001, alias="l2RegularizationLambda", ge=0)
    seed: int | None = None
    shuffle: bool = False
    smooth_training_data: bool | None = Field(default=None, alias="smoothTrainingData")
    smooth_evaluation_data: bool | None = Field(
        default=None, alias="smoothEvaluationData"
    )
    number_of_inputs: int | None = Field(default=None, alias="numberOfInputs")
    number_of_outputs: int | None = Field(default=None, alias="numberOfOutputs")
    network_type: str | None = Field(default=None, alias="networkType")

    @model_validator(mode="after")
    def validate_layout_parameters(self) -> "TrainingRequestDto":
        algorithm = self.network_structure_algorithm
        if algorithm in {"USER_DEFINED", "USER_DEFINED_RAND"}:
            if not self.network_layout:
                raise ValueError(f"networkLayout is required for {algorithm}")
        elif algorithm in {"HOUR_GLASS", "TAPERED_TREE"} and (
            self.number_of_hidden_layers is None or self.number_of_hidden_layers < 3
        ):
            raise ValueError(
                f"numberOfHiddenLayers of at least 3 is required for {algorithm}"
            )
        return self

    @field_validator(
        "years_to_train",
        "years_to_evaluate",
        mode="before",
        json_schema_input_type=list[int] | str,
    )
    @classmethod
    def parse_year_values(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        parts = value.split(",")
        if any(not part.strip() for part in parts):
            raise ValueError("CSV year lists cannot contain empty entries")
        try:
            return [int(part.strip()) for part in parts]
        except ValueError as error:
            raise ValueError("CSV year lists must contain integers") from error


class BatchRequestDto(TrainingRequestDto):
    number_of_batch_iterations: int = Field(alias="numberOfBatchIterations", gt=0)


class SimulationRequestDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    tournament_year: int = Field(alias="tournamentYear")


def _field_type_name(annotation: object) -> str:
    origin = get_origin(annotation)
    if origin is UnionType or origin is Union:
        members = [arg for arg in get_args(annotation) if arg is not NoneType]
        if len(members) == 1:
            return _field_type_name(members[0])
        return "union"
    if origin is Literal:
        return "string"
    if origin is list:
        return "array"
    if annotation is bool:
        return "boolean"
    if annotation is int:
        return "integer"
    if annotation is float:
        return "number"
    if annotation is str:
        return "string"
    if annotation is UUID:
        return "uuid"
    return "unknown"


def _literal_choices(annotation: object) -> list[str] | None:
    origin = get_origin(annotation)
    if origin is UnionType or origin is Union:
        members = [arg for arg in get_args(annotation) if arg is not NoneType]
        if len(members) == 1:
            return _literal_choices(members[0])
        return None
    if origin is Literal:
        return [str(value) for value in get_args(annotation)]
    return None


def _metadata_fields(dto: type[BaseModel]) -> list[dict[str, object]]:
    fields: list[dict[str, object]] = []
    for name, field in dto.model_fields.items():
        default = None if field.is_required() else field.default
        fields.append(
            {
                "name": name,
                "alias": field.alias or name,
                "type": _field_type_name(field.annotation),
                "required": field.is_required(),
                "default": default,
                "choices": _literal_choices(field.annotation),
            }
        )
    return fields


def create_sport_router(
    sport_id: str,
    dependencies: ApplicationDependencies,
    settings: AppSettings,
) -> APIRouter:
    router = APIRouter(prefix=f"/{sport_id.casefold()}", tags=[sport_id])

    @router.get("/networks", dependencies=[Depends(unknown_query_parameters(set()))])
    def list_networks() -> tuple[Mapping[str, object], ...]:
        return dependencies.models.list_networks(sport_id)

    # Declared before /networks/{network_id} so "summary" and "metadata" are not
    # parsed as UUIDs.
    @router.get(
        "/networks/summary", dependencies=[Depends(unknown_query_parameters(set()))]
    )
    def summarize_saved_networks() -> dict[str, object]:
        return summarize_networks(sport_id, dependencies.models.list_networks(sport_id))

    @router.get(
        "/networks/metadata", dependencies=[Depends(unknown_query_parameters(set()))]
    )
    def network_metadata() -> dict[str, object]:
        fields = _metadata_fields(BatchRequestDto)
        fields += _metadata_fields(SimulationRequestDto)
        return {"fields": fields}

    @router.get(
        "/networks/{network_id}",
        dependencies=[Depends(unknown_query_parameters(set()))],
    )
    def get_network(network_id: UUID) -> Mapping[str, object] | None:
        return dependencies.models.get_network(str(network_id), sport_id)

    @router.post("/networks", dependencies=[Depends(unknown_query_parameters(set()))])
    def train_network(body: TrainingRequestDto) -> Mapping[str, object] | None:
        schema = dependencies.registry.get(sport_id)
        request = _to_training_request(body, sport_id, schema, settings)
        outcome = dependencies.training.train(
            request,
            request_body=body.model_dump(
                by_alias=True, exclude_unset=True, mode="json"
            ),
        )
        return outcome.report

    @router.post(
        "/networks/batch",
        status_code=202,
        dependencies=[Depends(unknown_query_parameters(set()))],
    )
    def submit_batch(body: BatchRequestDto) -> Mapping[str, object]:
        if dependencies.batch is None:
            raise NotFoundError("batch service is not configured")
        schema = dependencies.registry.get(sport_id)
        request = _to_training_request(body, sport_id, schema, settings)
        return dependencies.batch.submit(
            request,
            number_of_iterations=body.number_of_batch_iterations,
            request_body=body.model_dump(
                by_alias=True, exclude_unset=True, mode="json"
            ),
        )

    @router.get(
        "/tournamentYears", dependencies=[Depends(unknown_query_parameters(set()))]
    )
    def tournament_years() -> tuple[int, ...]:
        if dependencies.tournaments is None:
            return ()
        return dependencies.tournaments.years(sport_id)

    @router.get(
        "/predictions/schedule",
        dependencies=[Depends(unknown_query_parameters({"lookbackDays"}))],
    )
    def predictions_schedule(
        lookback_days: Annotated[int, Query(alias="lookbackDays")] = 7,
    ) -> Mapping[str, object]:
        if dependencies.predictions is None:
            raise NotFoundError("predictions are not configured")
        return dependencies.predictions(sport_id, lookback_days)

    @router.get(
        "/trainingYears", dependencies=[Depends(unknown_query_parameters(set()))]
    )
    def training_years() -> tuple[int, ...]:
        if dependencies.available_training_years is not None:
            return dependencies.available_training_years(sport_id)
        return dependencies.registry.get(sport_id).training_years

    @router.post(
        "/simulations",
        response_class=PlainTextResponse,
        dependencies=[Depends(unknown_query_parameters(set()))],
    )
    def simulate(body: SimulationRequestDto, response: Response) -> str:
        if dependencies.tournaments is None:
            raise NotFoundError("tournament service is not configured")
        network_ids = [
            str(network["networkId"])
            for network in dependencies.models.list_networks(sport_id)
        ]
        output, networks_used = dependencies.tournaments.run_counted(
            sport_id,
            {
                "networkIds": network_ids,
                "tournamentYear": body.tournament_year,
            },
        )
        response.headers["X-Networks-Used"] = str(networks_used)
        return output

    if sport_id.casefold() == "ncaabb":

        @router.get(
            "/evaluate/networks/{network_id}/{evaluation_year}",
            dependencies=[Depends(unknown_query_parameters(set()))],
        )
        def evaluate_network(
            network_id: UUID, evaluation_year: int
        ) -> Mapping[str, object]:
            if dependencies.evaluation is None:
                raise NotFoundError("evaluation service is not configured")
            return dependencies.evaluation.evaluate(
                sport_id, str(network_id), evaluation_year
            )

    return router


def _to_training_request(
    body: TrainingRequestDto,
    sport_id: str,
    schema: SportSchema,
    settings: AppSettings,
) -> TrainingRequest:
    if body.network_type and body.network_type.casefold() != sport_id.casefold():
        raise ValidationError("networkType does not match route sport")
    if body.number_of_inputs not in (None, schema.input_width):
        raise ValidationError("numberOfInputs does not match sport schema")
    if body.number_of_outputs not in (None, schema.output_width):
        raise ValidationError("numberOfOutputs does not match sport schema")
    threshold = (
        body.network_performance_threshold
        if body.network_performance_threshold is not None
        else settings.performance_threshold
    )
    user_defined = body.network_structure_algorithm in {
        "USER_DEFINED",
        "USER_DEFINED_RAND",
    }
    return TrainingRequest(
        sport_id=sport_id,
        training_years=tuple(body.years_to_train),
        evaluation_years=tuple(body.years_to_evaluate),
        hidden_layer_count=None if user_defined else body.number_of_hidden_layers,
        max_epochs=body.max_epochs,
        evaluation_interval=body.evaluation_interval,
        reporting_interval=body.reporting_interval,
        max_network_error=body.max_network_error,
        performance_threshold=threshold,
        normalizer=body.normalizer,
        seed=body.seed,
        algorithm=body.network_structure_algorithm,
        user_layout=body.network_layout if user_defined else None,
        hidden_activation=body.activation,
        output_activation=body.output_activation,
        loss=body.loss or body.general_loss or "SPARSE_MCXENT",
        optimizer=body.optimizer,
        initializer=body.initializer,
        learning_rate=body.learning_rate,
        l2=body.l2,
        shuffle=body.shuffle,
        smooth_training_data=(
            body.smooth_training_data
            if body.smooth_training_data is not None
            else settings.smooth_training_data
        ),
        smooth_evaluation_data=(
            body.smooth_evaluation_data
            if body.smooth_evaluation_data is not None
            else settings.smooth_evaluation_data
        ),
    )
