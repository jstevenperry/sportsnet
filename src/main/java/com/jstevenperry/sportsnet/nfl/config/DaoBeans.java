/*
 * Copyright © 2021 J. Steven Perry
 * All rights reserved.
 */

package com.jstevenperry.sportsnet.nfl.config;

import com.jstevenperry.sportsnet.framework.persistence.SeasonDataDao;
import com.jstevenperry.sportsnet.framework.persistence.TournamentParticipantDao;
import com.jstevenperry.sportsnet.nfl.model.NflSeasonData;
import com.jstevenperry.sportsnet.nfl.persistence.NflSeasonDataFlatFileDao;
import com.jstevenperry.sportsnet.nfl.persistence.NflTournamentParticipantFlatFileDao;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * This is where the beans go that will be used for Data Access Objects.
 */
@Configuration("nflDaoBeans")
public class DaoBeans {

    private final NflNetworkUtils nflNetworkUtils;
    private final SportsnetProperties sportsnetProperties;

    public DaoBeans(final NflNetworkUtils nflNetworkUtils,
                    final SportsnetProperties sportsnetProperties) {
        this.nflNetworkUtils = nflNetworkUtils;
        this.sportsnetProperties = sportsnetProperties;
    }

    @Bean("nflSeasonDataDao")
    public SeasonDataDao<NflSeasonData> seasonDataDao() {
        //
        // Create the Flat File DAO type
        return new NflSeasonDataFlatFileDao(nflNetworkUtils, sportsnetProperties);
    }

    @Bean("nflTournamentParticipantDao")
    public TournamentParticipantDao tournamentParticipantDao() {
        //
        // Create the Flat File DAO type
        return new NflTournamentParticipantFlatFileDao(nflNetworkUtils, sportsnetProperties);
    }

}
