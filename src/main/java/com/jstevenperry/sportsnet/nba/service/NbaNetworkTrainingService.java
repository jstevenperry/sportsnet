package com.jstevenperry.sportsnet.nba.service;

import com.jstevenperry.sportsnet.framework.model.TournamentParticipant;
import com.jstevenperry.sportsnet.framework.persistence.SeasonDataDao;
import com.jstevenperry.sportsnet.framework.persistence.TournamentParticipantDao;
import com.jstevenperry.sportsnet.framework.service.AbstractNetworkTrainingService;
import com.jstevenperry.sportsnet.framework.util.AbstractNetworkUtils;
import com.jstevenperry.sportsnet.nba.config.NbaNetworkProperties;
import com.jstevenperry.sportsnet.nba.config.NbaNetworkUtils;
import com.jstevenperry.sportsnet.nba.config.SportsnetProperties;
import com.jstevenperry.sportsnet.nba.model.NbaSeasonData;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

@Service
public class NbaNetworkTrainingService extends AbstractNetworkTrainingService<NbaSeasonData> {

    private final SportsnetProperties sportsnetProperties;

    private final NbaNetworkProperties networkProperties;

    private final UUID serviceId;

    public NbaNetworkTrainingService(@Qualifier("nbaSeasonDataDao") final SeasonDataDao<NbaSeasonData> seasonDataDao,
                                     @Qualifier("nbaTournamentParticipantDao") final TournamentParticipantDao tournamentParticipantDao,
                                     @Qualifier("nbaNetworkUtils") final AbstractNetworkUtils networkUtils,
                                     final SportsnetProperties sportsnetProperties,
                                     final NbaNetworkProperties networkProperties) {
        super(seasonDataDao, tournamentParticipantDao, networkUtils, sportsnetProperties, networkProperties);
        this.sportsnetProperties = sportsnetProperties;
        this.networkProperties = networkProperties;
        this.serviceId = UUID.randomUUID();
    }

    @Override
    public String getNetworkType() {
        return NbaNetworkUtils.NETWORK_TYPE;
    }

    @Override
    protected String getSportsSpecificUri() {
        return sportsnetProperties.getSportsnetNbaUri();
    }

    @Override
    protected UUID getServiceId() {
        return this.serviceId;
    }

    @Override
    protected String getSport() {
        return networkProperties.getSport();
    }

    @Override
    public List<Double> seasonDataAsDoubleList(final NbaSeasonData nbaSeasonData, final Double resultClass, final boolean isTraining) {
        return NbaSeasonData.seasonDataAsDoubleList(nbaSeasonData, resultClass, isTraining);
    }

    @Override
    protected Integer getNumberOfInputs() {
        return getSeasonDataDao().getNumberOfInputs();
    }

    @Override
    protected Integer getNumberOfOutputs() {
        return getTournamentParticipantDao().getNumberOfOutputs();
    }

    /**
     * For NBA Basketball this is a little different. Teams labeled zero(0) didn't make it into the tournament,
     * so we don't need to account for this in the smoothing algorithm.
     */
    @Override
    protected List<String[]> smoothData(TournamentParticipant tournamentParticipant, String[] rowWinString) {
        final List<String[]> additionalDataRows = new ArrayList<>();
        final int numberOfVictories = tournamentParticipant.getNumberOfVictories();
        final int extraRows = switch (numberOfVictories) {
            case 1 -> 1;
            case 2 -> 3;
            case 3 -> 7;
            case 4, 5 -> 13;
            default -> 0;
        };
        // Smooth 3+
        for (int aa = 0; aa < extraRows; aa++) {
            additionalDataRows.add(rowWinString);
        }
        return additionalDataRows;

    }

}
