/*
 * Copyright © 2021 J. Steven Perry
 * All rights reserved.
 */

package com.jstevenperry.sportsnet.nfl.service;

import com.jstevenperry.sportsnet.framework.model.TournamentParticipant;
import com.jstevenperry.sportsnet.framework.persistence.SeasonDataDao;
import com.jstevenperry.sportsnet.framework.persistence.TournamentParticipantDao;
import com.jstevenperry.sportsnet.framework.service.AbstractNetworkTrainingService;
import com.jstevenperry.sportsnet.nfl.config.NflNetworkProperties;
import com.jstevenperry.sportsnet.nfl.config.NflNetworkUtils;
import com.jstevenperry.sportsnet.nfl.config.SportsnetProperties;
import com.jstevenperry.sportsnet.nfl.model.NflSeasonData;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

@Service
public class NflNetworkTrainingService extends AbstractNetworkTrainingService<NflSeasonData> {

    private final SportsnetProperties sportsnetProperties;
    private final NflNetworkProperties networkProperties;

    private final UUID serviceId;

    public NflNetworkTrainingService(@Qualifier("nflSeasonDataDao") final SeasonDataDao<NflSeasonData> seasonDataDao,
                                     @Qualifier("nflTournamentParticipantDao") final TournamentParticipantDao tournamentParticipantDao,
                                     @Qualifier("nflNetworkUtils") final NflNetworkUtils networkUtils,
                                     final SportsnetProperties sportsnetProperties,
                                     final NflNetworkProperties networkProperties) {
        super(seasonDataDao, tournamentParticipantDao, networkUtils, sportsnetProperties, networkProperties);
        this.sportsnetProperties = sportsnetProperties;
        this.networkProperties = networkProperties;
        this.serviceId = UUID.randomUUID();
    }

    @Override
    public List<Double> seasonDataAsDoubleList(final NflSeasonData nflSeasonData, final Double resultClass, final boolean isTraining) {
        return NflSeasonData.asDoubleList(nflSeasonData, resultClass, isTraining);
    }

    @Override
    public String getNetworkType() {
        return NflNetworkUtils.NETWORK_TYPE;
    }

    @Override
    protected String getSportsSpecificUri() {
        return sportsnetProperties.getSportsnetNflUri();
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
    protected List<String[]> smoothData(final TournamentParticipant tournamentParticipant, final String[] rowWinString) {
        final List<String[]> additionalDataRows = new ArrayList<>();
        final int numberOfVictories = tournamentParticipant.getNumberOfVictories();
        // Smooth 3+
        if (numberOfVictories >= 3) {
            additionalDataRows.add(rowWinString);
        }
        return additionalDataRows;
    }

    @Override
    protected Integer getNumberOfInputs() {
        return getSeasonDataDao().getNumberOfInputs();
    }

    @Override
    protected Integer getNumberOfOutputs() {
        return getTournamentParticipantDao().getNumberOfOutputs();
    }
}
